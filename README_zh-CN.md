> **Current development handoff / 最新开发状态：2026-11-11** — [docs/PROJECT_STATE_20261111.zh-CN.md](docs/PROJECT_STATE_20261111.zh-CN.md).
> Last verified runtime: native88d, 2026-11-03. Earlier “current” entries below are historical.

# 面向 LoongArch64 的 LineageOS Waydroid

[English](README.md)

本仓库是 LineageOS 23.2 / Android 16 移植到 LoongArch64 Waydroid 的源码入口。

`v0.2.3` 是当前对应源码与镜像的版本快照。`projects.tsv` 记录了该快照使用的各项目精确提交及源码树；兼容性与性能工作会继续在开发分支中推进。

> [!NOTE]
> 工具链公开引导流程、独立 Chromium WebView APK 和 LineageOS 镜像的干净构建均已验证，详见[可复现性状态](docs/REPRODUCIBILITY.md)。

当前系统已经能在 AOSC OS LoongArch64 主机上启动至 `sys.boot_completed=1`。原生 LoongArch64 ART、bionic、WebView、音频、网络和 Mesa 图形栈均经过运行验证。ARM64 应用原生库通过 LoongArch64 Berberis Native Bridge 运行，兼容性和转译性能仍在持续开发。

开发工作区现已包含带解释器回退的 ARM64 到 LoongArch64 区域化 Lite JIT、整数 IR 和持久化机器码缓存。当前验证通过的寄存器缓存会将部分访客 GPR 保存在 LoongArch 被调用者保存寄存器中，并将经过审计的 SIMD 值保存在 LSX 寄存器中；访客状态仍立即写穿到 `ThreadState`。9 月 24 日本地部署库通过 1,202 项普通设备测试和单独启用的跨 exec 缓存测试，共 1,203 项。该版本包含发布镜像之后尚未提交的开发改动，接续工作请先读[工作区交接](docs/WORKSPACE_HANDOFF.md)。

ARM64 应用也可以通过 Berberis 使用旧版 RenderScript 的计算和位图路径。Framework 会按需加载 ARM64 访客侧 `librs_jni.so`；原生 LoongArch64 RenderScript 仍保持禁用，因为其旧版 libbcc 编译器没有 LoongArch64 后端。最小 ARM64 测试应用与单独安装的 YouTube 21.34.243 均已完成运行验证；本仓库不分发 Google 专有 APK。旧版 RenderScript 的图形 Surface、FileA3D 和字体资源 API 尚未桥接。

测试结果、限制、已部署文件哈希和回滚位置详见带日期的[运行与转译状态](docs/RUNTIME_STATUS.md)。已发布的 [v0.2.3 镜像](https://github.com/factfinding/waydroid-loongarch64-builds/releases/tag/v0.2.3-lineage-23.2) 对应其发布快照；此后的本地库部署单独记录，不会自动包含在该镜像中。

## 源码组织

- GitHub 上具有准确上游的 Android 和 Waydroid 项目使用 fork，开发分支统一为 `loongarch64/lineage-23.2`。
- 没有准确 GitHub 镜像的 AOSP 项目，以保留作者信息的补丁序列放在 `patches/`。
- Chromium WebView 源码发布在 [`factfinding/chromium`](https://github.com/factfinding/chromium) 的 `loongarch64/webview-151.0.7922.71` 分支。
- Clang、Rust、VNDK 和 WebView 等大型构建产物不进入普通 Git 历史。
- LLVM 21 与 Rust 1.88 的源码修改和已有构建输入记录在 [`toolchains/`](toolchains/README.md)。
- `projects.tsv` 记录每个项目的源码路径、发布方式、来源和当前精确提交。
- 统一源码标签与各组件标签的规则见 [`docs/VERSIONING.md`](docs/VERSIONING.md)。

源码关系如下：

```text
LineageOS 23.2 / Android 16
  + Waydroid 官方 base-patches-36
  + LoongArch64 平台适配
  + LoongArch64 Berberis Native Bridge
  + ARM64 访客侧 RenderScript 计算/位图运行时
  + Chromium 151 LoongArch64 WebView
```

## 相关仓库

- [可部署的 system/vendor 镜像](https://github.com/factfinding/waydroid-loongarch64-builds)
- [Waydroid 宿主端修改和软件包](https://github.com/factfinding/waydroid)
- [AOSC OS LXC seccomp 构建](https://github.com/factfinding/aosc-os-abbs)
- [Chromium LoongArch64 WebView 源码](https://github.com/factfinding/chromium/tree/loongarch64/webview-151.0.7922.71)
- [Berberis LoongArch64 Native Bridge](https://github.com/factfinding/platform_frameworks_libs_binary_translation/tree/loongarch64/lineage-23.2)

## 构建

公开 manifest、补丁队列和工具链引导脚本已经提供。完整的同步和构建流程见[构建说明](docs/BUILDING.md)。

```bash
source build/envsetup.sh
lunch lineage_waydroid_loongarch64-bp4a-userdebug
m -j8 systemimage vendorimage
```

为了兼容 ARM64 应用，应使用 4 KiB 页面大小的 LoongArch64 内核。在文档采用的 WSL2 构建环境中不要超过 `-j8`。

## 许可证

本仓库原创脚本和文档采用 Apache-2.0。Android、LineageOS、Waydroid、Chromium 及第三方组件继续使用各自的上游许可证和版权声明，详见 [docs/LICENSES.md](docs/LICENSES.md)。
