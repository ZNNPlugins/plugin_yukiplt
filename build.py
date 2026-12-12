#!/usr/bin/env python3
"""Build this standalone engine; no parent ZNNext checkout is used."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import urlsplit
from urllib.request import urlopen
import zipfile

ROOT = Path(__file__).resolve().parent
LIBCXX_VERSION = "30.0.16248370"
LIBCXX_SHA256 = "8bb6839964cdd5b814255c2674a9bb4a7ba5a6b2e15284c307694a571e8d5f7c"
LIBCXX_URL = f"https://repo1.maven.org/maven2/org/lsposed/libcxx/libcxx/{LIBCXX_VERSION}/libcxx-{LIBCXX_VERSION}.aar"


def run(arguments, **kwargs):
    return subprocess.run(arguments, check=True, cwd=ROOT, **kwargs)


def git(*arguments):
    return subprocess.check_output(["git", "-C", str(ROOT), *arguments], text=True).strip()


def repository_url(value):
    if re.fullmatch(r"[^@\s]+@[^:\s]+:.+", value):
        host, path = value.split("@", 1)[1].split(":", 1)
        value = f"https://{host}/{path}"
    elif value.startswith("ssh://"):
        parts = urlsplit(value)
        value = f"https://{parts.hostname}{parts.path}"
    parts = urlsplit(value)
    if parts.scheme not in {"https", "http"} or not parts.hostname or parts.username or parts.password:
        raise ValueError("repository must be a public HTTP(S) URL; set --repository after creating your remote")
    return value


def version_metadata(options, manifest):
    if Path(git("rev-parse", "--show-toplevel")).resolve() != ROOT:
        raise ValueError("initialize and commit this independent repository before building")
    if git("rev-parse", "--is-shallow-repository") == "true":
        raise ValueError("a full Git history is required to calculate versionCode; fetch --unshallow")
    version = int(git("rev-list", "--count", "HEAD"))
    repository = options.repository or git("config", "--get", "remote.origin.url")
    metadata = {"name": manifest["name"], "id": manifest["id"], "versionCode": version,
                "repository": repository_url(repository), "backendAbi": manifest["backendAbi"]}
    update_url = options.update_url or manifest.get("updateUrl")
    if update_url:
        parts = urlsplit(update_url)
        if parts.scheme not in {"https", "http"} or not parts.hostname or parts.username or parts.password:
            raise ValueError("updateUrl must be an HTTP(S) URL")
        metadata["updateUrl"] = update_url
    return metadata


def libcxx_package(override):
    base = ROOT / "build" / "deps"
    archive = Path(override).resolve() if override else base / f"libcxx-{LIBCXX_VERSION}.aar"
    if not archive.is_file():
        if override:
            raise ValueError(f"libcxx AAR not found: {archive}")
        base.mkdir(parents=True, exist_ok=True)
        temporary = archive.with_suffix(".part")
        with urlopen(LIBCXX_URL, timeout=60) as response, temporary.open("wb") as output:
            shutil.copyfileobj(response, output)
        temporary.replace(archive)
    if hashlib.sha256(archive.read_bytes()).hexdigest() != LIBCXX_SHA256:
        raise ValueError(f"libcxx checksum mismatch: {archive}")
    destination = base / "libcxx"
    if not (destination / "prefab/modules/cxx/include/type_traits").is_file():
        with zipfile.ZipFile(archive) as package:
            package.extractall(destination)
    return destination / "prefab/modules/cxx"


def write_cxx_config(package, abi, destination):
    library = package / "libs" / f"android.{abi}" / "libcxx.a"
    if not library.is_file():
        raise ValueError(f"libcxx has no library for {abi}")
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "cxxConfig.cmake").write_text(
        'if(NOT TARGET cxx::cxx)\n  add_library(cxx::cxx STATIC IMPORTED)\n'
        '  set_target_properties(cxx::cxx PROPERTIES\n'
        f'    IMPORTED_LOCATION "{library.as_posix()}"\n'
        f'    INTERFACE_INCLUDE_DIRECTORIES "{(package / "include").as_posix()}")\nendif()\n')


def build_abi(options, manifest, metadata, abi, package):
    legacy = abi == "armeabi"
    ndk = options.ndk_legacy if legacy else options.ndk
    if not ndk:
        raise ValueError(f"set {'--ndk-legacy (r16b)' if legacy else '--ndk'} for {abi}")
    ndk = Path(ndk).expanduser().resolve()
    build = ROOT / "build" / abi
    generated = build / "metadata"
    generated.mkdir(parents=True, exist_ok=True)
    for kind in manifest["kinds"]:
        value = dict(metadata, abi=abi, kind=kind)
        raw = json.dumps(value, separators=(",", ":"), ensure_ascii=True)
        source = ('extern "C" __attribute__((used, section(".znn_plugin"), aligned(1), visibility("default")))\n'
                  'extern const char znn_plugin_metadata[] = ' + json.dumps(raw) + ';\n')
        (generated / f"{kind}.cpp").write_text(source)
    cxx = build / "prefab"
    if not legacy:
        write_cxx_config(package, abi, cxx)
    arguments = [options.cmake, "-S", str(ROOT), "-B", str(build), "-G", "Ninja",
                 f"-DCMAKE_TOOLCHAIN_FILE={ndk}/build/cmake/android.toolchain.cmake",
                 f"-DANDROID_NDK={ndk}", f"-DANDROID_ABI={abi}", "-DANDROID_PLATFORM=android-21",
                 f"-DANDROID_STL={'c++_static' if legacy else 'none'}",
                 f"-DCMAKE_BUILD_TYPE={options.build_type}", f"-DZNN_METADATA_DIR={generated}",
                 f"-DZNN_CARGO_JOBS={options.jobs}", f"-Dcxx_DIR={cxx}",
                 "-DCMAKE_POLICY_VERSION_MINIMUM=3.5"]
    run(arguments)
    run([options.cmake, "--build", str(build), "--target", "plugins", "--parallel", str(options.jobs)])
    destination = ROOT / "dist" / abi
    destination.mkdir(parents=True, exist_ok=True)
    for kind in manifest["kinds"]:
        name = f"lib{kind}_{manifest['id']}.so"
        artifact = build / "out" / name
        if not artifact.is_file():
            raise ValueError(f"missing build artifact: {artifact}")
        shutil.copy2(artifact, destination / name)
        toolchains = list((ndk / "toolchains/llvm/prebuilt").glob("*/bin/llvm-strip"))
        if toolchains:
            run([str(toolchains[0]), "--strip-unneeded", str(destination / name)])


def main():
    manifest = json.loads((ROOT / "plugin.json").read_text())
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--abi", action="append", choices=manifest["abis"])
    parser.add_argument("--ndk", default=os.environ.get("ANDROID_NDK_HOME") or os.environ.get("ANDROID_NDK_ROOT"))
    parser.add_argument("--ndk-legacy", default=os.environ.get("ANDROID_NDK_LEGACY"))
    parser.add_argument("--libcxx-aar", default=os.environ.get("ZNN_LIBCXX_AAR"))
    parser.add_argument("--repository")
    parser.add_argument("--update-url")
    parser.add_argument("--jobs", type=int, default=os.cpu_count() or 2)
    parser.add_argument("--cmake", default=os.environ.get("CMAKE", "cmake"))
    parser.add_argument("--build-type", choices=["Release", "Debug"], default="Release")
    parser.add_argument("--metadata-only", action="store_true")
    options = parser.parse_args()
    metadata = version_metadata(options, manifest)
    if options.metadata_only:
        print(json.dumps(metadata, indent=2))
        return
    abis = options.abi or manifest["abis"]
    package = libcxx_package(options.libcxx_aar) if any(abi != "armeabi" for abi in abis) else None
    for abi in abis:
        build_abi(options, manifest, metadata, abi, package)
    print(f"Built {manifest['name']} versionCode {metadata['versionCode']} in dist/")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
