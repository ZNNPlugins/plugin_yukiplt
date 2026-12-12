# YukiPLT plugin

Standalone ZNNext backend ABI 4 adapter. This repository builds only **YukiPLT**, using pinned upstream Git submodules. It does not depend on a parent ZNNext checkout. It is an independent adapter and is not the original ZygiskNext project.

## Build

```sh
git submodule update --init --recursive
python3 build.py --abi arm64-v8a --ndk /path/to/android-ndk --repository https://your-host/your-account/plugin_yukiplt
```

Omit `--abi` to build all supported ABIs: arm64-v8a, armeabi-v7a, x86_64, x86, riscv64. The legacy `armeabi` build requires `--ndk-legacy /path/to/ndk-r16b`. Modern builds use the pinned LSPosed static libcxx AAR, checksum verified; `--libcxx-aar` allows a local copy. Rust engines additionally require `cargo-ndk` and the Android Rust targets. Frida Gum builds its source dependencies separately and can take longer.

After configuring your remote, `--repository` defaults to `git remote origin` (SSH remotes become HTTPS links). A complete Git history and at least one commit are required; `versionCode` is `git rev-list --count HEAD`. `--update-url <URL>` embeds an optional Magisk-compatible update JSON endpoint. No placeholder repository or update URL is embedded.

Outputs: `dist/<ABI>/libplt_yukiplt.so`. Each ELF contains `.znn_plugin`, a NUL-terminated JSON record with `name`, `id`, `kind`, `abi`, `backendAbi`, `versionCode`, `repository`, and optional `updateUrl`. This metadata can be read without executing the library.

## Release and install

Pushing a tag runs the GitHub Actions workflow. Every supported ABI is built, then a ZIP with `<ABI>/lib*.so` entries and a Magisk-compatible `update.json` is published. Releases embed `https://<repository>/releases/latest/download/update.json`; the installed version is compared against JSON `versionCode`, without GitHub API calls. The release name is informational.

Use `python3 release.py --repository https://host/account/plugin_yukiplt --tag <tag>` to package a locally completed `dist/`. For other hosting services, supply their update JSON URL with `--update-url` and publish the same JSON fields yourself. Install libraries under `/data/adb/zygisknextsu/plugins/<ABI>/`; the main module never installs these engines. Changes apply to newly injected processes.

## Source and licensing

`upstream-lock.json` records each upstream URL and commit. `.gitmodules` and Git links preserve those pins. The adapter and host-service support retain their SPDX notices and `LICENSE` / `LICENSE-DCLPL`; upstream components retain their own licenses. The ABI support is a versioned snapshot, so changing the loader's backend ABI requires reviewing and updating it here.
