#!/usr/bin/env python3
"""Create a release ZIP and Magisk-compatible update.json."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from urllib.parse import quote
import zipfile

ROOT = Path(__file__).resolve().parent


def package_release(repository, tag):
    if not re.fullmatch(r"https?://[^\s]+", repository):
        raise ValueError("repository must be an HTTP(S) repository URL")
    manifest = json.loads((ROOT / "plugin.json").read_text())
    version = int(subprocess.check_output(["git", "-C", str(ROOT), "rev-list", "--count", "HEAD"], text=True))
    output = ROOT / "release"
    output.mkdir(exist_ok=True)
    name = f"plugin_{manifest['id']}-{version}.zip"
    artifacts = []
    for abi in manifest["abis"]:
        for kind in manifest["kinds"]:
            file = ROOT / "dist" / abi / f"lib{kind}_{manifest['id']}.so"
            if not file.is_file():
                raise ValueError(f"release is incomplete: {file}")
            artifacts.append(file)
    with zipfile.ZipFile(output / name, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for artifact in artifacts:
            archive.write(artifact, artifact.relative_to(ROOT / "dist"))
    base = repository.removesuffix(".git").rstrip("/")
    release_url = f"{base}/releases/download/{quote(tag, safe='')}"
    update = {"version": str(version), "versionCode": version, "zipUrl": f"{release_url}/{name}",
              "changelog": f"{release_url}/changelog.md"}
    (output / "update.json").write_text(json.dumps(update, indent=2) + "\n")
    (output / "changelog.md").write_text(f"# {manifest['name']}\n\nCommit count: {version}\n\nTag: {tag}\n")
    (output / "SHA256SUMS").write_text(hashlib.sha256((output / name).read_bytes()).hexdigest() + "  " + name + "\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", required=True)
    parser.add_argument("--tag", required=True)
    args = parser.parse_args()
    package_release(args.repository, args.tag)
