# Android 16 seamless 宿主窗口边界与拖动修正

验收时间：2026-10-08 22:40:49 CST。接续 [21:32 的基础适配](SEAMLESS_ANDROID16_20261008.md)。
用户反馈的“窗口被限制在 Waydroid 桌面内”已在鼠标标题栏拖动路径修正并部署。

## 原因和实现

原 HWC 虽按 task ID 建立独立 Wayland toplevel，但每个宿主窗口仍是全局 1340×800，
子图层仍用 Android 显示坐标。Shell 标题栏拖动改变 Android task bounds；移出虚拟屏幕后，
SurfaceFlinger 已经裁掉那部分内容。最初观察到 TapTap bounds `(959,221)-(1380,797)`、
小红书 bounds `(-111,41)-(853,617)`，两者宿主 frame 都是 1340×800。

本次修改：

- HWC 按任务所提交图层的 displayFrame 并集确定宿主几何，将子表面位置换成任务局部坐标。
  输入保留 Android 全局坐标；父表面输入使用对应原点，pointer enter 也刷新位置。
  销毁窗口时清理输入表面映射。尺寸提示不再改变共享 Android 显示器。
- 新增兼容继承的 `vendor.waydroid.window@1.3::beginMove(taskId)`。HWC 验证按下状态和
  指针所属窗口，使用原 Wayland button serial 调用 `xdg_toplevel.move`。
  同时给 Android 补发抬起，避免宿主接管后 Android 留下按住状态。
- 两套 Shell caption handler 接入该接口。空白标题栏直接交给宿主；应用名称/菜单及按钮区域
  超过拖动阈值才接管，普通点击继续由 Android 处理。接管前在原坐标结束 Android 定位状态。
  完整界面、触摸屏输入、接口不可用等路径沿用原处理。
- HWC/接口库、vendor manifest、product compatibility matrix 和 SystemUI 配套部署。
  旧 1.0/1.1/1.2 客户端继续可用。

## 验证

构建命令（`lineage_waydroid_loongarch64-bp4a-userdebug`）：

```bash
m -j8 hwcomposer.waydroid SystemUI systemimage vendorimage
```

三次构建成功，日志在 `logs/seamless-geometry-20261008/build*.log`。
六个项目的补丁反向检查及重复应用检查通过，原有 ViewRootImpl/WaydroidAppCompat 修改未变。
上一阶段 119/119 SurfaceFlinger snapshot 测试是历史验证，本次没有重跑或修改其实现。

运行验证使用 `tests/seamless/host-pointer.py` 的真实 Linux uinput 鼠标，以及 KWin frame 和
Android task bounds 对照，未用 KWin 脚本直接设置窗口位置：

- 最终 SystemUI：应用名称拖动使 Canvas task 20 的宿主 frame 从 `(290,115)` 移到
  `(1515,171)`，440×550；Android bounds 始终是 `(80,100)-(520,650)`。
  再拖空白处移到 `(1403,233)`，完整窗口在物理屏幕内、超出原 Waydroid 桌面范围。
- 点击同一应用名称成功显示 Handle Menu；截图 `seamless-menu-final.png`。
  移动后内容点击得到 task 20 的 DOWN/UP，文本框收到宿主键盘 `asd`。
- 点击 caption 关闭按钮只删除 task 20。SurfaceView task 21 保持可见并继续刷新至 frame 1600。
- 同一最终 HWC 上，SurfaceView 宿主 y 从 178 移到 833 后再移回 295，Android bounds 不变。
  真实右下角拖动使窗口从 520×550 变成 598×608，匹配 Android bounds；其他两个应用的
  宿主位置和尺寸不变。此组运行在最终按钮改动之前，HWC 二进制相同。
- 最终版本重启后 `show-full-ui` 仍为一个 1340×800 的 Waydroid 窗口。
  结束时恢复独立模式，TapTap 为 421×576，小红书为 964×576，测试 APK 已卸载。
  用户任务在会话恢复时回到虚拟显示范围内，原尺寸保留。

证据目录：`logs/seamless-geometry-20261008/`，尤其是 `label-drag-final.json`、
`tasks-before-label-drag.txt` / `tasks-after-label-drag.txt`、`blank-drag-final.json`、
`menu-surfaces-final.txt`、`probe-final.log`、`caption-close-final.json`、
`tasks-after-close-final.txt`、`probe-after-close-final.log`、`final-verification.json`。

## 部署状态与限制

最终验收 boot=1，session/container RUNNING；zygote64/surfaceflinger/system_server 为 206/250/454，
crash buffer 为空。九个 feature 文件全部与冻结 SHA 相同，30 个第三方包/UID 与操作前一致。
`persist.waydroid.multi_windows=true`，`waydroid.active_apps=com.taptap`；宿主实际焦点可独立切换。
共享尺寸仍为 1340×800。Berberis SHA `0d0fbccac2a479e67a6839592047474abc717f0826e640c63f125c98494d514f`
及 memory=64/ahead=1/monitor=0、disk=128、cache/prewarm/IR/bundles=1 均保持。
宿主 boot ID `db356e9c-67af-40fc-b6ee-dda219e41407` 未变；system/vendor incremental 仍为 `1790420521`。
未安装完整镜像、清除原有应用数据/缓存或删除备份，未重跑游戏和 Berberis 性能测试。

本次不是每任务虚拟显示器实现。窗口大小仍由 Android 决定，HWC 将宿主 min/max size 同步为
该尺寸；完整宿主边框缩放、平铺/最大化协商、独立 DPI、跨屏缩放未实现。
右下角 Android resize 已验证，其他边缘的宿主锚点行为不能据此视为完整原生缩放。
触摸屏标题栏拖动仍走 Android。物理屏幕之外的部分仍由宿主正常裁切。

Android 16 的 Desk 根任务迁移问题仍存在：已有独立 root task 可能在 Desk 激活后隐藏。
本轮测试准备分别将 probe task 18 和最终的 task 20 用 `am stack move-task TASK_ID 5 true`
移入当时的 Desk root；只操作测试任务，不应将其当作迁移问题已修复的证据。
本次菜单验证也不等于所有应用弹窗、IME、旋转或游戏已通过。

## 冻结产物与回滚

权威产物为 `logs/seamless-geometry-20261008/candidate-final/`，包含完整九文件集合；
`features/seamless-a16/validated-artifacts.json` 记录全部路径/SHA。新 HWC SHA 为
`4d7e60a850f0fbf632d3a3c35dfdbd5d095b7b827af62bec53f3f76bd297204d`，
最终 SystemUI SHA 为 `acc1ac33cf4133b089f317a8769ae75d07ffc604553b8c6ff6fe17a3e1509f6a`。
源码仍未提交/推送，完整六项目功能补丁在 `features/seamless-a16/patches/`。
不要用 `candidate-initial/` 替代最终产物；它未处理标题栏按钮区域的拖动。

备份均已下载并按 SHA 校验，原件保留：

- `/var/lib/waydroid/deploy-backups/20261008-220911-seamless-geometry/`：本轮五文件部署前状态，
  可完整恢复到 21:32 的基础版。包含旧 HWC、SystemUI、两个 XML，以及新接口库原本不存在的记录。
- `/var/lib/waydroid/deploy-backups/20261008-222740-seamless-caption/`：最后一次仅更新 SystemUI
  前的中间版。完整回退本轮时无需先恢复它，前一个备份覆盖相同 SystemUI 路径。

仅回退本轮（保留之前基础多窗口和 Berberis）：

```bash
ssh la64-device 'env XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus waydroid session stop'
ssh la64-root 'set -e
systemctl stop waydroid-container
python3 /var/lib/waydroid/deploy-backups/20261008-220911-seamless-geometry/overlay.py rollback /var/lib/waydroid/deploy-backups/20261008-220911-seamless-geometry
systemctl start waydroid-container'
ssh la64-device 'nohup env XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus waydroid session start > /home/noctis/waydroid-session.log 2>&1 < /dev/null &'
ssh la64-device 'env XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus waydroid show-full-ui'
```

若要回退整个 seamless 功能，先在 Android 运行时按基础报告关闭 multi_windows，停止会话/
容器后先执行上面 geometry 备份的 rollback，再依次执行基础报告中的
`20261008-210729-seamless-a16`、`20261008-204039-seamless-a16` rollback，最后启动。
不能遗漏新的接口库和两个 XML，否则恢复旧 HWC 后会留下不配套的接口声明。
