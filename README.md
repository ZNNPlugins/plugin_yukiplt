# YukiPLT plugin

Standalone ZNNext backend ABI 4 adapter for **YukiPLT**. Pinned upstream engines are Git submodules. This repository has no dependency on a parent ZNNext checkout and is not the original ZygiskNext project.

## CMake build

```sh
git submodule update --init --recursive
export ANDROID_NDK_HOME=/path/to/ndk-30.0.16248370
cmake --preset arm64-v8a -DPLUGIN_REPOSITORY=https://github.com/ZNNPlugins/plugin_yukiplt
cmake --build --preset arm64-v8a --parallel 4
```

All metadata, supported ABIs, and build parameters are in `PluginConfig.cmake`, `CMakePresets.json`, and `src/CMakeLists.txt`. `PLUGIN_REPOSITORY` defaults to [https://github.com/ZNNPlugins/plugin_yukiplt](https://github.com/ZNNPlugins/plugin_yukiplt), and `PLUGIN_UPDATE_URL` defaults to [https://raw.githubusercontent.com/ZNNPlugins/plugin_yukiplt/refs/heads/update/update.json](https://raw.githubusercontent.com/ZNNPlugins/plugin_yukiplt/refs/heads/update/update.json). Both can be overridden with `-D` for other hosts; repository URLs may end in `.git`. `PLUGIN_LICENSE` is arbitrary text describing the adapter license. The SSH origin is `git@github.com:ZNNPlugins/plugin_yukiplt.git`.

Supported presets: `arm64-v8a`, `armeabi-v7a`, `x86_64`, `x86`, `riscv64`. Modern builds fetch a pinned LSPosed static libcxx AAR and verify its SHA-256; `-DPLUGIN_LIBCXX_AAR=/path/to/file.aar` supplies a local copy.

CMake requires a complete Git history and reads the commit count to embed `versionCode`. Outputs: `dist/<ABI>/libplt_yukiplt.so`. Each ELF contains a retained `.znn_plugin` section with NUL-terminated JSON fields `name`, `id`, `kind`, `abi`, `backendAbi`, `versionCode`, `repository`, `license` (arbitrary text), and optional `updateUrl`; metadata is readable without loading the library.

## Release and install

Tag pushes build every supported ABI and publish separate `.so` assets plus ZNNext plugin `update.json`. Release asset names include the ABI: `lib<kind>_<id>-<ABI>.so`. The JSON maps `libUrl[ABI][kind]` to each library's tagged release URL, so the updater selects the installed plugin's exact ABI and inline/PLT kind. After the release succeeds, GitHub Actions publishes `update.json` and `changelog.md` to the `update` branch. The embedded `updateUrl` points to that branch's raw JSON. Updates compare JSON `versionCode` to the embedded commit count and need no GitHub API. The release title is informational.

For local packaging after all ABIs are built:

```sh
cmake -DPLUGIN_OBJCOPY=/path/to/llvm-objcopy -DPLUGIN_TAG=v1 -DPLUGIN_RELEASE_BASE=https://host/account/repo/releases/download/v1 -P cmake/Release.cmake
```

`PLUGIN_RELEASE_BASE` is explicitly configurable for GitLab and other hosts. Packaging validates each ELF's architecture and embedded ABI before publishing its `.so`, update JSON, changelog, and checksums. For manual installation, rename the asset to `libinline_<id>.so` or `libplt_<id>.so` and place it under `/data/adb/zygisknextsu/plugins/<ABI>/`. The WebUI updater downloads only the matching library and verifies its repository, ABI, filename, and version before installing. The main module never installs engines; changes apply to newly injected processes.

## Source and licenses

`upstream-lock.json` records each upstream URL and commit; Git links and `.gitmodules` preserve the pins. Adapter/host support retain SPDX notices, `LICENSE`, and `LICENSE-DCLPL`. Upstream submodules retain their own licenses. The included host-service SDK is a versioned ABI snapshot; update it explicitly when the loader ABI changes.

The exported `znn_plugin_query()` returns metadata ABI 1 (`PluginMetadata`) with the same fields as the ELF section. This interface and the backend vtable are checked by the loader.
