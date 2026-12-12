# YukiPLT plugin

Standalone ZNNext backend ABI 4 adapter for **YukiPLT**. Pinned upstream engines are Git submodules. This repository has no dependency on a parent ZNNext checkout and is not the original ZygiskNext project.

## CMake build

```sh
git submodule update --init --recursive
export ANDROID_NDK_HOME=/path/to/ndk-30.0.16248370
cmake --preset arm64-v8a -DPLUGIN_REPOSITORY=https://your-host/your-account/plugin_yukiplt
cmake --build --preset arm64-v8a --parallel 4
```

All metadata, supported ABIs, and build parameters are in `PluginConfig.cmake`, `CMakePresets.json`, and `src/CMakeLists.txt`. Fill `PLUGIN_REPOSITORY` with your repository URL or pass it with `-D`; it may end in `.git`. It is intentionally empty until you choose your remote. `PLUGIN_LICENSE` is arbitrary text describing the adapter license; `PLUGIN_UPDATE_URL` is optional and points to a Magisk-compatible update JSON document. Repository and update settings are host-neutral.

Supported presets: `arm64-v8a`, `armeabi-v7a`, `x86_64`, `x86`, `riscv64`. `armeabi` additionally needs `ANDROID_NDK_LEGACY` pointing to NDK r16b. Modern builds fetch a pinned LSPosed static libcxx AAR and verify its SHA-256; `-DPLUGIN_LIBCXX_AAR=/path/to/file.aar` supplies a local copy. Rust dependencies require cargo-ndk and Android Rust targets; Frida Gum's upstream build uses its bundled Python tooling internally.

CMake requires a complete Git history and reads the commit count to embed `versionCode`. Outputs: `dist/<ABI>/libplt_yukiplt.so`. Each ELF contains a retained `.znn_plugin` section with NUL-terminated JSON fields `name`, `id`, `kind`, `abi`, `backendAbi`, `versionCode`, `repository`, `license` (arbitrary text), and optional `updateUrl`; metadata is readable without loading the library.

## Release and install

Tag pushes build every supported ABI and publish a ZIP plus Magisk-compatible `update.json`. GitHub Actions supplies this repository's URL and `releases/latest/download/update.json` automatically. Updates compare JSON `versionCode` to the embedded commit count and need no GitHub API. The release title is informational.

For local packaging after all ABIs are built:

```sh
cmake -DPLUGIN_OBJCOPY=/path/to/llvm-objcopy -DPLUGIN_TAG=v1 -DPLUGIN_RELEASE_BASE=https://host/account/repo/releases/download/v1 -P cmake/Release.cmake
```

`PLUGIN_RELEASE_BASE` is explicitly configurable for GitLab and other hosts. The ZIP contains only `<ABI>/libinline_*.so` / `<ABI>/libplt_*.so`. Other release attachments hold update JSON, changelog, and checksum. Place libraries under `/data/adb/zygisknextsu/plugins/<ABI>/` or use the WebUI updater. The main module never installs engines; changes apply to newly injected processes.

## Source and licenses

`upstream-lock.json` records each upstream URL and commit; Git links and `.gitmodules` preserve the pins. Adapter/host support retain SPDX notices, `LICENSE`, and `LICENSE-DCLPL`. Upstream submodules retain their own licenses. The included host-service SDK is a versioned ABI snapshot; update it explicitly when the loader ABI changes.

The exported `znn_plugin_query()` returns metadata ABI 1 (`PluginMetadata`) with the same fields as the ELF section. This interface and the backend vtable are checked by the loader.
