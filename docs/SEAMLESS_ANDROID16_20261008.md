# Android 16 / LoongArch64 Waydroid 多窗口适配

此记录描述 21:32 基础版；当前版本及回滚前置步骤见 [22:40 宿主几何修正](SEAMLESS_HOST_GEOMETRY_20261008.md)。

最终验收：2026-10-08 21:32 CST。

2026-10-08，在 LineageOS 23.2 / Android 16 上完成基础 seamless 多窗口适配，
并在 AOSC / Loongson 3A6000 / KDE Wayland 设备部署验证。当前保留
`persist.waydroid.multi_windows=true`；可以使用完整 Android 界面，也可以从宿主启动独立应用窗口。
这是六个文件的 overlay 更新，完整 system/vendor 镜像已构建但没有部署。

## 实现

- WindowManager 给应用窗口和有应用身份的 Task 加上 `TID:<id>#<package>/<name>`。
  新建 Task 的 surface 可能早于 base intent，因此 Shell 的窗口装饰容器也明确携带身份。
- SurfaceFlinger Android 16 snapshot 路径沿实际父子关系传播身份，涵盖 BLAST、
  ContextWrapper 创建的 SurfaceView 和标题栏。重挂父节点会更新归属，相对 Z-order 不会；
  系统窗口中断应用身份继承，输入法使用独立的 `InputMethod` 窗口。
- CompositionEngine 将身份交给既有 Waydroid HWC。多窗口下，带身份的图层禁用 compositor
  圆角、阴影、模糊和边框，避免应用主体被合入无法按任务拆分的 GPU client target。
  关闭多窗口并重启后恢复普通效果处理；没有改 secure/protected 的安全约束。
- 实际运行的 `lineage-sdk` 服务，以及通用 `frameworks/waydroid` 服务，都为宿主启动请求
  freeform。Android 桌面内的启动仍遵循原有策略，不强制不可调整大小的应用支持窗口化。
- 更新原生任务服务的 Android 16 Binder 调用编号。宿主焦点事件复制任务 ID 后释放
  HWC 窗口锁，再调用 Android，修复合成与焦点切换互相等待的问题。
- 剪贴板接收不再从 Wayland 回调中 roundtrip/阻塞读管道；单独读取线程支持取消旧传输，
  每次读取上限 2 秒 / 1 MiB。DesktopWallpaperActivity 不生成宿主应用窗口。

源码分布在 `frameworks/base`、`frameworks/native`、`frameworks/waydroid`、
`lineage-sdk`、`hardware/waydroid`。没有修改 Berberis、JNI/信号 ABI、寄存器分配或应用数据。
原有 ViewRootImpl / WaydroidAppCompat 未提交修改逐字保持。此次源码未提交、未推送。

[补丁队列及基线版本](../features/seamless-a16/README.md)可用以下命令重放：

```bash
./scripts/apply-seamless-patches.sh /path/to/lineage-waydroid-23.2
```

脚本先检查所有项目，再应用尚未应用的补丁。测试和辅助程序见
[tests/seamless](../tests/seamless/README.md)。

## 验证

- `m -j8 services surfaceflinger vendor.waydroid.task@1.0-service libsurfaceflinger_unittest systemimage vendorimage`
  通过；后续焦点修复的完整增量构建也通过。已有 SurfaceFlinger 测试包装器少传的
  `canAllocateHwcDisplayIdForVDS` 参数一并补齐。
- LoongArch64 设备 `LayerSnapshotTest.*` **119/119 通过**，包含 7 个新增 Waydroid 用例。
  初次新增断言漏算系统自动追加的图层编号，修正后通过；没有隐藏失败用例。
- 原生任务代理与 stub 的编号和当前构建生成的 Java AIDL 对照通过。
- 宿主 ClipboardReader 测试通过：完整/未完成传输、替换不关闭管道的来源、更新本地内容、
  有未完成读取时退出。实际多窗口切换期间没有再次卡在剪贴板读取。
- 同一个测试包的独立 Canvas 和 SurfaceView 任务同时持续刷新；KWin 确认两个独立窗口。
  Android 任务边界调整到 `20,60–620,680` 与 `650,60–1250,680`，内容和标题栏随之更新。
- KWin 选择窗口会分别聚焦 Android task 19 / 18。通过 Linux uinput 注入宿主键盘，
  经 Wayland 和中文输入法提交后，task 19 收到 `asd`，task 18 收到 `androidinputasdasd`
  （其中前缀由 Android input 控制输入，末尾由宿主键盘产生）。编辑框定位使用 Android input。
- 从宿主关闭 task 18 的窗口，只删除该任务；task 19 继续运行。随后也成功关闭 task 19。
- “设置”和“计算器”同时具有各自的宿主窗口。`show-full-ui` 合回一个 Waydroid 窗口；
  多窗口关闭后的独立重启也验证了完整界面。最后重新启用多窗口并启动完整界面。
- 测试 APK 已卸载。设备 trial 末尾 crash buffer 为空；未测游戏 FPS、长时间稳定性或所有应用。

最终六文件 SHA 与冻结产物相符，Berberis SHA 不变；30 个第三方包/UID 与操作前一致。
最终 boot=1、session/container RUNNING、crash buffer 为空，框架 PID 204/261/453。
最终摘要为 `logs/seamless-a16-20261008/final-verification.json`。

权威证据位于工作区 `logs/seamless-a16-20261008/`：
`build-effects.log`、`build-confirm.log`、`build-focus.log`、`snapshot-tests-effects.log`、
`probe-final-input.log`、`windows-real-apps-ready.json`、`activities-after-close.txt`、
`seamless-final-two.png`。原始失败与堆栈也保留，便于区分候选版本。

## 使用与边界

当前已启用，可从 Linux 应用菜单启动 Android 应用，或运行：

```bash
waydroid app launch com.android.settings
waydroid app launch com.android.calculator2
waydroid show-full-ui
```

更改 `persist.waydroid.multi_windows` 后需要重启 Waydroid 会话，HWC 在启动时读取该开关。
开关用 `waydroid prop set persist.waydroid.multi_windows true` 或 `false` 设置。

这仍是基础适配，使用既有 Waydroid 的全局显示尺寸及宿主窗口模型；没有增加独立 DPI、
每任务虚拟显示器或完整的宿主边框拖动缩放实现。多窗口的 Android compositor 圆角等效果被关闭。
全屏限制应用、游戏、受保护视频、旋转、复杂弹窗及输入法布局尚未完整验证。

试验中，已经在前台的全屏任务立即改为 freeform，曾留在 Android Desktop 的桌面根任务之外，
随后打开桌面内任务时前者被 Android 隐藏。普通宿主新启动和重启后恢复的双窗口已通过；
已有全屏任务遇到此问题时，关闭该任务后从宿主重新启动。此次没有声称解决所有
fullscreen↔desktop 的任务迁移情形。

## 安装文件与回滚

最终冻结产物：`logs/seamless-a16-20261008/candidate-final/`。
[完整路径与 SHA-256](../features/seamless-a16/validated-artifacts.json)：

| 文件 | SHA-256 前缀 |
|---|---|
| `/system/framework/services.jar` | `1e9df0f10098` |
| `/system/bin/surfaceflinger` | `555b792646c9` |
| `/system/bin/hw/vendor.waydroid.task@1.0-service` | `b37ba9791462` |
| `/system/framework/org.lineageos.platform.jar` | `03c3e7e2dc6e` |
| `/system/system_ext/priv-app/SystemUI/SystemUI.apk` | `f33b797362b1` |
| `/vendor/lib64/hw/hwcomposer.waydroid.so` | `ac072fac236a` |

备份已下载并校验，保留在设备 `/var/lib/waydroid/deploy-backups/`：

1. `20261008-204039-seamless-a16`：首次三个系统文件更新前的原文件和 overlay 状态。
2. `20261008-210729-seamless-a16`：六文件更新前状态，前三文件是早期候选，另三文件是原版。
3. `20261008-211600-seamless-focus`：最后焦点锁修复前后的 HWC 库。

还有一次传输尚未完成时校验失败的 prepare 目录，未用于安装；不要把它当有效回滚目录。
完整回滚必须先执行第二份备份的 rollback，再执行第一份；只回滚第二份会留下早期候选。
以下命令假定 Android 仍可运行 `setprop`，并在工作区已配置 SSH aliases：

```bash
ssh la64-root 'lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/setprop persist.waydroid.multi_windows ""'
ssh la64-device 'env XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus waydroid session stop'
ssh la64-root 'set -e
systemctl stop waydroid-container
python3 /var/lib/waydroid/deploy-backups/20261008-210729-seamless-a16/overlay.py rollback /var/lib/waydroid/deploy-backups/20261008-210729-seamless-a16
python3 /var/lib/waydroid/deploy-backups/20261008-204039-seamless-a16/overlay.py rollback /var/lib/waydroid/deploy-backups/20261008-204039-seamless-a16
systemctl start waydroid-container'
```

随后按 `DEVICE.md` 以 noctis 启动会话并立即 `show-full-ui`，检查 boot_completed 和 crash buffer。
这会移除本次新增的六个覆盖文件，保留 Berberis overlay；不需要更换镜像或清理 Android 数据。
安装的 Berberis SHA 仍为 `0d0fbcca…`，memory=64 MiB、ahead=1、monitor=0、disk=128 MiB，
cache/prewarm/IR/bundles=1 保持。历史 Genshin warm-start 问题未作为本次修复项。
