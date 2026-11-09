# Waydroid 关闭后重新打开：崩溃修复与现场验证

已于 2026-10-25T15:36:05+0800 完成部署验收。只替换 HWC：`37ae5e3b927e4dbfb79e185d46a696a9ea31c44de7940b0e1bf17451a8a641a3`；原 HWC `067f7942b0b1ede185ca8d04a8f2f1354f878a875a12efb78f8c21e9a82eb312`。翻译运行库仍为 `7f683fc487ca3a3579c43c4d5d4166568bca6c9e1a1c4c658bf2bc9e0ab6ac00`。

## 现场与定位

用户流程是从开始菜单打开 Waydroid，关闭标题栏窗口，再从开始菜单打开；也会先打开应用再关闭。10 月 25 日 15:09:39 的真实崩溃位于 `xdg_toplevel_handle_close → recursive_mutex::lock → pthread_mutex_lock`，空指针访问。15:09:43 又有 SIGPIPE，15:10:50 有无效 FD 导致 Wayland 断连及 abort；init 连带重启 SurfaceFlinger 和 Zygote。宿主及容器没有因此重启。

随后现场曾出现 SurfaceFlinger 查询超时，但在取得线程栈前图形服务已于 15:14:53 收到 SIGTERM 并重建，该 SIGTERM 来源未确认。本轮诊断当时没有发终止/重启命令。后来还观察到无窗口时容器 FROZEN；这是空闲暂停，不能单独作为死锁证据。因此本次修复直接针对已证实的关闭回调生命周期缺陷，不宣称此前每一次等待或所有 Wayland/FD 故障均有同一根因。

旧关闭回调先同步调用 Android removeTask/removeAllVisibleRecentTasks；任务移除会触发合成与窗口清理，回来后仍读取原 window->display/taskID/appID 并加锁，存在窗口销毁后继续访问的问题。仅改为持锁调用 Binder 会引入合成线程等待同一把锁的死锁，故没有采用该做法。

## 实现

XDG surface/toplevel 监听器改用生命周期更长的 display 作为 userdata，通过协议对象到窗口的登记表，在 windowsMutex 下查找；窗口销毁时先删除登记项，再销毁协议对象。创建阶段的独立 configure 队列也登记未发布窗口，因此原先用于避免创建死锁的逻辑保留。迟到的 configure/close 找不到窗口就安全返回。

关闭操作先在窗口锁内复制 taskID，核对登记项与当前拥有者相同，标记忽略并删除本地窗口。释放锁后才发唤醒按键和 Android 任务移除请求；跨调用仅保留 display 与复制的字符串，不再持有旧 window 指针。同名新窗口不会被旧关闭回调再次删除。完整界面仍关闭可见任务，单任务关闭语义保留。

源码：[回调处理](../../lineage-waydroid-23.2/hardware/waydroid/hwcomposer/wayland-hwc.cpp)、[窗口登记表](../../lineage-waydroid-23.2/hardware/waydroid/hwcomposer/wayland-hwc.h)、[可测试的关闭处理](../../lineage-waydroid-23.2/hardware/waydroid/hwcomposer/WindowCallback.h)、[测试](../../lineage-waydroid-23.2/hardware/waydroid/hwcomposer/WindowCallbackTest.cpp)、[增量补丁](../../logs/window-close-20261025/implementation.patch)。修改前当前 HWC 源码与 10 月 10 日已部署版本的 source-iteration9.json 记录逐项一致；保留此前未提交功能改动，没有安装中间 SystemUI 输出。

## 验证

- 新增四项测试：任务删除前本地对象已销毁且不持锁；通知过程中另一合成线程能取得锁并创建同名替代窗口；完整界面/特殊窗口复制身份；销毁后的旧回调、未发布对象及不同拥有者安全处理。
- 4 项新增测试、6 项窗口状态、3 项视口裁剪、5 项像素处理通过。新增测试以 GCC AddressSanitizer/UndefinedBehaviorSanitizer 再运行通过。首次 AOSP Clang sanitizer 独立链接缺少 UBSan vptr 运行时，保留失败日志，改用宿主 GCC 完成检查；生产组件仍由 AOSP 工具链构建。
- HWC 和测试构建通过，system/vendor 镜像构建通过；仅部署 HWC。
- 按桌面文件 `Exec=waydroid`，以 noctis 执行同一入口；通过 KWin 对唯一 Waydroid 主窗口发送与关闭按钮相同的关闭请求。八轮交替主界面与 Android 设置应用，最后一轮关闭后等待 35 秒，仍为 RUNNING，因此不算自动冻结覆盖。每轮重新打开后核对图形查询和四个核心进程 PID；全部保持相同，未新增崩溃日志。另行主动将已关闭窗口的容器冻结，验证同一桌面入口能从 FROZEN 唤醒到 RUNNING；不是观察到自动冻结。

| 轮次 | 场景 | 关闭后容器状态 | 重开到窗口可见 s | 图层查询 ms |
|---:|---|---|---:|---:|
| 1 | launcher | RUNNING | 1.12 | 39.5 |
| 2 | settings | RUNNING | 1.12 | 37.0 |
| 3 | launcher | RUNNING | 1.07 | 46.1 |
| 4 | settings | RUNNING | 1.09 | 44.2 |
| 5 | launcher | RUNNING | 1.07 | 50.9 |
| 6 | settings | RUNNING | 1.16 | 46.4 |
| 7 | launcher | RUNNING | 1.09 | 37.6 |
| 8 | settings | RUNNING | 1.11 | 43.1 |

这里验证的是关闭/重建和服务可响应，不是全应用稳定性或游戏性能测试。新旧 AOT/JIT 查询、缓存容量与安全策略均未改动。旧图形组件其他窗口生命周期路径以及独立的 DMA-BUF FD 问题未做全面重写。

冻结恢复耗时 0.88 秒，核心进程 PID 保持不变。

证据：[冻结恢复](../../logs/window-close-20261025/evidence/freeze-test.json)、[回调测试](../../logs/window-close-20261025/window_callback.log)、[内存检查](../../logs/window-close-20261025/asan.log)、[八轮操作](../../logs/window-close-20261025/evidence/ui-rounds.json)、[测试日志](../../logs/window-close-20261025/evidence/ui-test.log)、[最终设备状态](../../logs/window-close-20261025/evidence/final-check.json)。原始诊断保存在本机相邻 restart-check-20261025/。

## 备份、保留与回滚

备份目录 `/var/lib/waydroid/deploy-backups/20261025-window-close/`，保存原 HWC、配置/包/属性清单、原崩溃日志和 tombstone；停机会话后归档 overlay 与配置，已下载 Mac 并校验。不是完整应用数据镜像。

186 包及 UID、应用数据、其他 overlay 文件和配置摘要保留；SELinux Disabled，fs-verity 默认 auto，多窗口/翻译器属性未变，宿主 boot ID 未变。新版 AOT/JIT 运行库未回退。会话为部署主动重启一次；八轮关闭/重开没有重启 Android 核心进程。测试结束保留主界面。

需要回滚时先以 noctis 停止会话，确认 LXC STOPPED，再执行备份目录 rollback.py，仅恢复旧 HWC；随后以 noctis 启动会话。旧版含本次已定位的关闭缺陷，回滚仅为撤销新版本提供手段。

[备份摘要](../../logs/window-close-20261025/backup-sha256.json)、[部署记录](../../logs/window-close-20261025/evidence/deployed.json)、[回滚脚本](../../logs/window-close-20261025/rollback.py)。源码、补丁与文档未提交/推送。
