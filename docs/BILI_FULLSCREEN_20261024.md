# 哔哩哔哩独立窗口全屏按钮无效（2026-10-24）

结论：哔哩哔哩 9.5.0 在自己的全屏按钮处理函数中，检测到 Android 多窗口模式后
直接返回，不执行后续方向/全屏操作。与此前标题栏占用内容高度的问题不同。

## 证据

- 当前 Activity 为 freeform，`mLastReportedMultiWindowMode=true`，窗口 547×777。
- 实际宿主鼠标点击全屏按钮后，其 View 命中 hover；另用 Android 坐标直接点击，
  仍无全屏切换。点击前后请求方向均为 PORTRAIT，task bounds 不变。
- 检查本地 `iBiliPlayer-bili.apk`，并与设备实际安装 APK 核对 SHA-256 完全一致：
  `618b8517d6226300c7223b22b9c9d985df4e2a339d9ea957e96f60cea7a9bf6a`。
  versionCode=9050300、versionName=9.5.0、targetSdk=35。
- DEX 中 `GeminiPlayerFullscreenWidget.r(...)` 的首个判断调用
  `Activity.isInMultiWindowMode()`；为真时调用 ToastHelper，随后跳到函数末尾。
  只有为假时才继续调用播放器方向代理的 `switchOrientation()`/`enterFullScreen()`。
- Toast 资源 `0x7f11385a` 的中文为“分屏模式下暂不支持全屏播放”。
- 框架 `WindowConfiguration.inMultiWindowMode()` 对 freeform 返回 true。
  因而它不仅包含通常理解的左右分屏，也包含 Waydroid 的独立自由窗口。

原始证据在工作区 `logs/bili-fullscreen-20261024/`：`apk-identity.json`、
`fullscreen-widget.txt`、`resources.txt`、点击前后 Activity dump 与截图。
本轮只做 UI 复现和读取 APK，没有修改 APK、系统组件或多窗口配置。

## 处理边界

仅调整标题栏/内容尺寸不能通过应用内部这个判断。宿主最大化/全屏也不等于 Android
Activity 离开 freeform，不能把这两者当作按钮兼容已修复。

若保留独立窗口，需要设计按应用选择的多窗口兼容处理，并同时验证 Android 状态报告、
应用方向与宿主窗口切换/退出恢复；尚未实现。另一条路径是回到真正的 Android 单窗口
全屏模式，但会影响当前独立窗口使用方式，本轮未切换。
