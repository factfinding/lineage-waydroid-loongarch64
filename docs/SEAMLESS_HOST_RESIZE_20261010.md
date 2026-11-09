# Android 16 seamless：宿主缩放、最大化与全屏

状态：已部署并完成本轮验收，2026-10-10 23:30:15 CST。源码未提交/推送。

## 实现

`vendor.waydroid.window@1.4` 继承 1.3，增加鼠标原生边缘/角落缩放、最大化/全屏请求、
最小尺寸提示及单向 configure 回调。HWC 使用真实 Wayland 按键 serial 发起宿主 grab，
释放 Android 的按下状态，防止结束后遗留拖动。宿主给出的最新尺寸经 Shell 更新任务；
对应 Android 图层几何准备好后才确认 configure，旧帧不会提前确认新尺寸。
初始/激活时未指定尺寸的 configure 不会把启动动画的临时图层并集强加给任务。
任务背景的首次带缓冲提交延迟到首帧 task geometry 和子图层就绪，避免先映射整块
Android 画布、再被宿主当作新窗口大小反馈。

Shell 保留 Android 16 标题栏提供的任务信息：尚未进入 organized Desk 的任务也可能已有
标题栏，不能只从 ShellTaskOrganizer 的任务表查找。尺寸变更通过无缩放动画的窗口变更
transition 同时更新应用和标题栏，同一任务在处理期间只保留最新 configure。
无圆角窗口也允许从内侧 resize inset 发起缩放。最大化/还原按钮和菜单全屏使用宿主状态。
全屏保留 Android 标题栏，便于退出；这不是隐藏标题栏的应用沉浸模式。
seamless 下未导出的 Android 状态栏/导航栏/通知面板不接收触摸或键盘焦点，避免截获
全屏标题栏和底部内容的点击；完整界面和锁屏仍保留系统栏输入。

共享 Android 画布在 seamless 模式启动时容纳当前宿主输出，单个任务 configure 不改变
全局显示尺寸。独立宿主窗口不再为 Android 系统栏预留 stable inset，避免全屏被向下推
31 像素并裁剪；完整界面仍保留原规则。任务在 Android 画布中的坐标与宿主位置独立；扩大时把 Android 任务保留在
画布内部。一个 freeform 任务覆盖整个画布时，不因 Android 内部的覆盖判断而隐藏其他
seamless freeform 任务。完整界面/关闭多窗口时仍走原有 Android 可见性规则。

窗口创建期间仍持有窗口锁，但初始 configure 和校准改由临时独立 Wayland 事件队列处理。
使用工厂 proxy wrapper 让新对象从创建时就属于该队列，完成后切回主队列、排空旧事件，
再销毁临时队列。此前线程栈显示创建线程持锁执行默认队列 roundtrip，默认分发线程
在 configure 回调等待同一把锁，导致 HWC/SF 死锁。保留 `final7-hwc-stack.txt`、
`final7-sf-stack.txt`；这比把窗口消失一律归因于休眠更准确。

## 分辨率与部署

设备 HDMI-A-1 为 1920×1080、scale=1。旧 `wm size` override 为 1340×800，导致逻辑显示
与物理画布不一致，产生内容放大和裁剪。本轮执行 `wm size reset` 并重启会话；旧值保存在
备份的 `display-settings-before.json`。`persist.waydroid.width=1340`、height=800 保留，
供关闭多窗口后的原有尺寸选择使用。不要把清除 override 误记为没有配置变更。

本轮起点的完整回滚目录：
`/var/lib/waydroid/deploy-backups/20261010-220026-seamless-resize/`。
其 mounted-before、overlay-before、candidate、状态与原配置均已下载并校验；原备份保留。
后续 SystemUI 迭代另存备份，不能用迭代备份替代本轮起点。

权威候选/最终十文件集合记录在 `logs/seamless-resize-20261010/candidate-final/manifest.json`。
十个 seamless overlays 加上 Berberis 共十一个。完整 system/vendor 镜像只构建，不部署。
Berberis 保持 `8332b6aa70e931ad5d6af022bdcf8310d44471c5639016b19e2abbc7ccfd959f`；
应用数据、持久缓存、监控记录及所有旧备份保留。

## 验证记录

证据目录：`logs/seamless-resize-20261010/`。

- `waydroid_task_window_state_test`：6/6，通过旧帧不可提前确认、最新请求合并、最大化/
  全屏还原、宿主指定还原尺寸、单轴零尺寸提示，以及激活时不采用临时图层尺寸。
- `WmTests` 构建被五个原有错误阻塞：TestPhoneWindowManager 中缺失两个 Home 行为字段，
  DeviceStateAutoRotateSettingControllerTests 三处找不到 getNaturalRotation。相关现有文件
  与 HEAD 一致，见 `wmtests-unrelated-errors.json`。新增两个 TaskFragment 可见性和两个 Task stable-inset 用例未运行。
- 最终产品构建：`build-iteration9.log` 成功（1 分 28 秒）；`build-iteration7.log`
  成功构建最终 services.jar，`build-iteration4.log` 完成最终 SystemUI。第 9 次构建
  再次检查全部请求模块和 system/vendor 镜像，全部候选文件与冻结源码对应。
- `WMShellUnitTests` 编译成功（`build-shell-tests.log`），设备安装停留在 committed/0.9
  阶段，普通和关闭依赖自动安装的两次尝试均未完成。已取消本轮安装会话
  1894583316 / 107207428；未运行几何用例，不能记为通过。
  `package-install-final.txt` 保留取消前状态；重启后 `package-sessions-final.txt`
  确认活动、完成及历史安装会话为空，测试包未安装。
- 最终 HWC/框架组合：四边、右下角原生鼠标缩放通过，左/上拖动保持另一边不动。
  宿主与 Android 尺寸完全一致；鼠标边界取整允许 1 像素。最终普通窗口为
  `(203,94) 898×638`，内容点击 `(858,598)` 的 DOWN/UP 均准确。
- 标题栏最大化为 `(0,0) 1920×1030`，菜单全屏为 `(0,0) 1920×1080` 且 KWin
  `fullscreen=true`。全屏底部 `(1850,1060)` 点击到达应用；标题栏中心 `(1821,27)`
  可还原。最大化、菜单全屏、KWin 全屏/退出均准确恢复原位置和 `898×638` 大小。
  KWin 左半屏为 `960×1030`，再次切换恢复原几何。
- 新建 SurfaceView 独立窗口初始 `1354×761`，没有被临时背景放大为全屏。
  设置测试夹具 `560×430` 后原生右下角拖到 `649×479`，SurfaceView 缓冲跟随；
  宿主键盘输入 `asd` 到达该任务。这里仅设置任务尺寸，没有迁移 Desk 根任务。
- Canvas 全屏时，另一个宿主窗口仍在 `(1101,200) 649×479`，Android 和宿主尺寸不变。
  两个窗口持续存在；SurfaceFlinger 的 Canvas 帧号 `3013→3087`、SurfaceView BLAST
  帧号 `468→542`，应用帧计数也推进。关闭 SurfaceView 只移除其任务，Canvas 保留。
- 详细证据：`edge-results.json`、`accept-results.json`、`accept-final9.log`、
  `accept-two-final9.log`、`accept-two-sf-{before,after}.txt`、`accept-tile-final9.log`。
  `source-iteration9.json` 与十个冻结/产品文件逐一核对通过，六项目补丁重复应用检查通过。
- 完整界面回到单个 Waydroid 窗口，状态栏输入恢复（`full-ui-input.txt`）。关闭多窗口
  重启后为 `1340×800`；重新开启并重启后为 `1920×1080`，均无 `wm size` override。
  完整界面沿用固定共享画布尺寸；在 1080p 的非全屏桌面工作区会大于可用高度，
  本轮没有增加整桌面视口缩放。验收重点是独立应用窗口的宿主几何。
- 最终 `sys.boot_completed=1`，session/container RUNNING，zygote64/SF/system_server
  PID `206/256/450`，重启后 crash buffer 为空。原始 pidof 快照还捕获到短暂保留
  zygote 名称的 4603，随后进程表确认其为 TapTap pushservice；它不是第二个框架进程。
  TapTap 独立窗口为 `(688,134) 543×761`，active_apps=com.taptap。
- 十个 seamless 文件、Berberis、全部 11 个 overlay SHA 和 30 个第三方包/UID 核对通过。
  Berberis 仍为 8332b6aa，64 MiB/ahead=1/monitor=0、disk=128、cache/prewarm/IR/bundles=1
  保持；宿主 boot ID 未变。主配置两文件逐字节不变，五个无关源码文件逐字节保留。
  探针已卸载，两种测试 APK 的 Android/宿主六份临时上传经 SHA 核对后移除。
  测试时将 screen_off_timeout 从 60000 改为 600000，现已恢复 60000。
  证据：`final-verification.json`、`final-overlays.json`、`mode-{disabled,restored}.json`、
  `host-configs-preserved.json`、`unrelated-source-preserved.json`、`cleanup-uploads.json`。

早期候选与中断构建日志保留，不作为最终候选通过的证据。原有 ViewRootImpl、
WaydroidAppCompat 修改按本轮起点逐字节保留。六项目 feature 补丁队列需与最终源码一致。

## 最终文件

完整十文件清单为 `features/seamless-a16/validated-artifacts.json`；本轮更新/新增如下。

| 文件 | SHA-256 |
| --- | --- |
| `system/framework/services.jar` | `a2c89c7a79115116c859992af5374283c800becc9d54c6524ce644c125392a94` |
| `system/system_ext/priv-app/SystemUI/SystemUI.apk` | `f0b22de6c65cfbfcb01be7c4b030a7c11071056bf2ffde9096e862dd2a9bfaa4` |
| `vendor/lib64/hw/hwcomposer.waydroid.so` | `067f7942b0b1ede185ca8d04a8f2f1354f878a875a12efb78f8c21e9a82eb312` |
| `vendor/etc/vintf/manifest/manifest_waydroid.xml` | `3b87da2cc07abf677cbac3d77e5366f093ee656537b3f3df0c39708a55efa2da` |
| `system/product/etc/vintf/compatibility_matrix.xml` | `f9097cee0a6b0148c7c1f6cbe2382423837fa756bfe2e6b79077fcd8c93a99aa` |
| `vendor/lib64/vendor.waydroid.window@1.4.so` | `ca5bc6f9e571b5bcf5def390d25483e95d83754067d09124a9afb6a241d834da` |

## 回滚

先以 noctis 停止会话，再以 root 停止容器服务；确认 LXC STOPPED 后运行：

```bash
python3 /var/lib/waydroid/deploy-backups/20261010-220026-seamless-resize/overlay.py rollback \
    /var/lib/waydroid/deploy-backups/20261010-220026-seamless-resize
```

该脚本恢复本轮起点的五个旧文件及 window@1.4 库原先不存在的状态。随后启动容器服务、
以 noctis 启动会话/UI，等待 Android 就绪，再恢复旧逻辑尺寸：

```bash
lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/wm size 1340x800
```

核对 window@1.3、原 vendor/product XML、HWC/SystemUI/services，以及 Berberis 和缓存属性。
本步骤恢复到 10 月 8 日 seamless 几何版本，并保留 10 月 10 日的 Berberis 库。
若要回退整个 seamless，先执行上述回退，再依次执行 10 月 8 日 geometry、210729、204039
备份的回退；不要跳过接口库/XML 或移除备份。

## 边界

不提供每窗口独立虚拟显示或独立 DPI。跨显示器/不同缩放比例、触屏宿主拖动、非自由缩放
应用、游戏、复杂弹窗和 IME 仍需专门验证。Android Desk 根任务迁移并非本轮整体重写的对象；
测试若使用任务迁移夹具，必须单独记录，不能据此宣称迁移策略已修复。
