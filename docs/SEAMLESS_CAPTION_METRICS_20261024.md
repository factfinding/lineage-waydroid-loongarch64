# Waydroid 视频窗口与动态标题栏尺寸（2026-10-24）

状态：实际修复为按内容比例与实测 caption Insets 调整窗口。SystemUI 实验已回滚，
原有 framework 源码状态已恢复；最终验收记录见下方。

## 现场与原因

哔哩哔哩宿主窗口为 1354×761，标题栏为 54 像素。Android 正确消费了 caption Insets，
内容容器为 1354×707；该视频页面的半屏播放器却按宽度固定为 16:9，内部高 762
（1354×9/16 向上取整），导致底部重播/分享被裁掉。
这不是宿主窗口的 fullscreen 标志：现场 KWin `fullscreen=false`。

正常按父容器布局的对照程序顶部、底部标记均完整。另一个按 Display metrics 布局的
测试程序也能产生裁切，但那是独立问题，不能据此把哔哩哔哩的固定比例播放器归因于
系统未通知标题栏 Insets。

## 已采用的处理

在工作区运行：

```sh
lineage-waydroid-loongarch64/scripts/fit-waydroid-content.py --package tv.danmaku.bili --apply
```

工具读取目标自由窗口 task 的真实 caption Insets，以
`ceil(contentWidth * 9 / 16) + captionHeight` 计算外部高度。
本机由 1354×761 调为 1354×816；播放器和内容容器均高 762，底部按钮完整显示。
标题栏没有固定常数；可通过 `--aspect` 指定其他内容比例，`--width` 指定内容宽度。
默认不带 `--apply` 时只预览，多 task 时通过 `--task` 明确选择。
Android task 坐标与宿主窗口位置独立：工具随后通过 KDE/KWin 会话把目标窗口移回桌面
工作区；仅在目标宿主窗口当前活跃时同步 Android task 焦点。宿主侧按包名和实际尺寸
唯一匹配，无法唯一确认时不移动其他窗口并报错。`--desktop-host` 默认 `la64-device`。
本地辅助脚本 `scripts/waydroid-fit-host.py` 通过 SSH 临时执行，不安装常驻服务。

这是一次窗口调整，不会锁定后续自由缩放，也不会修改应用 APK。手动再次压低窗口，
该页面的固定比例半屏播放器仍可能超出可用区域；可重新执行工具。
全局 DPI、Waydroid 画布、其他应用窗口和数据不作修改。

## 验证

证据：工作区 `logs/seamless-caption-20261024/`。

- 原现场、普通父布局与 metric 布局对照已截图、保存窗口/Activity 层级。
- `bili-content-fit/`：实际播放器/内容容器同为 1354×762，结束页重播/分享完整显示。
- `accepted-fit-validation.log`：原 SystemUI 上的 54→72→54 像素实际标题栏循环全部通过。
  三次内容区均为 1354×762；顶部黄色/底部绿色标记可见，鼠标点击底部均回报
  `bottom=true`，三次重复 dry run 均不累加高度。
- `fit-host-recovery.json`：72 像素标题栏下，宿主窗口 y=479、高834 会超出屏幕；
  已按 KWin 工作区移至 y=196，保持内容尺寸。最终实际应用也验证了同样的位置修正。

可复现测试程序及仅允许修改其私有 task 的 density/resize 助手位于
`tests/caption-insets/`。只改变测试 task 的 density，以验证实际 54/72 像素标题栏；
不改变系统全局 density。

## 未采用的系统尺寸兼容实验

曾尝试为现代应用按包名设置 appBounds 并保留原 caption consumption；随后发现
appBounds-only 更新会被 Android 16 的公共配置通知过滤，产生启动过程的旧尺寸。
实验补充了 screen-size 配置同步及清理；相关单元测试 11/11 通过，但该机制不解决
哔哩哔哩按宽度固定播放器比例的问题，因此未作为此次修复保留。

中间 SystemUI 曾临时安装并重启 Waydroid 验证，随后恢复原 APK；七个涉及的 framework
源码/测试文件均按本轮开始前备份精确恢复，保留之前已有的未提交改动。
实验增量仅归档于日志目录 `source-delta.patch`，不在正式集成 patch queue 中。
最终配置候选的完整 SystemUI 构建主动取消；不要使用本轮中间 build output 部署系统。
测试 APK 安装的 `--skip-verification` 只针对本地测试 APK；没有修改全局验证设置。

## 备份与最终组件

设备备份：`/var/lib/waydroid/deploy-backups/20261024-caption-insets/`；原 APK 和
配置/属性/包清单已下载到本地 `logs/seamless-caption-20261024/backup/` 并核验。

恢复后的 SystemUI SHA-256：
`f0b22de6c65cfbfcb01be7c4b030a7c11071056bf2ffde9096e862dd2a9bfaa4`。
Berberis 保持：
`c867874936a37eec3eee5d7693bd0ee1d8b091cc1afc76c4d88e282001e3734f`。

只临时操作过 SystemUI overlay；没有替换镜像对、翻译库或应用数据。
保留 Berberis memory=64、disk=128、ahead=1、monitor=0。
`persist.waydroid.caption_compat.*` 本轮试验属性均已清空；没有开启应用兼容覆盖。
回滚后启动阶段出现一次哔哩哔哩 FocusEvent 超时 ANR（19:17:37），随后重新打开应用；
测试程序立即 force-stop/relaunch 还触发了旧窗口关闭与新任务启动的竞争，测试输入
通过明确选择当前 Android task 焦点恢复。它们不是本轮尺寸工具已修复的稳定性问题。
保留诊断，不以画面修复声称解决 ANR 或所有多窗口焦点问题。
`accepted-final/assertions.json` 确认 186 个原包/UID 全部一致，系统组件摘要、全部原
Berberis 属性、全局 density/显示大小未变，宿主 boot ID 未变；Waydroid session 与
LXC 均运行、boot=1。最终 crash buffer 为空，但上述 ANR 观察仍需保留。
两个本轮测试包及其三个上传文件已清理；备份保留。应用数据未清除。

最终实际应用窗口为 1354×816，内容与播放器均 1354×762。启动期间初始黑屏截图
不是最终显示结果；最终截图与 Activity 层级见 `bili-visible-final.*`。
工作区改动未提交或推送。
