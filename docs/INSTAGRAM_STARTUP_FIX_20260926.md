# Instagram 启动闪退与重开阻塞修复（2026-09-26）

当前设备已安装合并修复库。Instagram 为 448.0.0.52.84；本轮处理两个
实际复现的 Berberis 问题，没有改应用 APK、清除应用数据或关闭 JIT。

## 根因和改动

1. **陷阱字误解码。** 启动时 `Lacrima_startup` 在线程内处理 C++ 异常。
   运行内存中 `libc++_shared.so` 的 `0x23c48` 入口从 `0xa9bd7bfd` 改为
   `0xf4ccffcc`。旧解码器忽略分支编码的固定 bit 30，将它当作
   `CBZ x12, #-0x66008`；捕获现场的 x12=0，因此跳入未映射地址而 SIGSEGV。
   修复拒绝 compare/test-and-branch 的这一保留编码，走正常 SIGILL 处理。
   实测同一陷阱字交给应用处理后，应用继续进入首页。没有把该指令当作 NOP。
   此处确认的是运行时字节与错误解码路径，没有追踪写入陷阱字的具体指令。
2. **fork 继承宿主调用表锁。** 重复关闭/启动时，`BloksDeviceGpuM` 子进程
   继承其他线程持有的 `g_host_calls_mutex`，永久阻塞在 `RunHostCallFromGuest`。
   残留子进程持有 Binder 描述符，导致 Android 拒绝启动新的主进程。
   在非 CLONE_VM 的 guest clone 路径中，复制前冻结调用表，父/子/失败路径
   均解锁；与已有持久缓存、监控和 TranslationCache 的 fork 处理配合。
   保留已有包装函数映射，锁在实际调用宿主函数之前释放。

源码位于 `frameworks/libs/binary_translation/`，新增一项解码回归和一项
设备 fork 回归，并扩展 clone 失败后的锁释放检查。已有未提交修改保留；本轮未提交。

## 验证

- 解码单元测试 19/19 通过；新用例对保存的旧解码器运行时失败，构成前后对照。
- 新 fork 回归在旧 clone 路径上稳定复现子进程死锁，测试在 3 秒后自行收回子进程；
  修复后约 210 ms 通过。五项 GuestForkTest 全通过，包括 clone 失败后的 errno/锁检查。
- `m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests` 成功。
- 最终设备套件 3,623 项通过、2 个可选项跳过；跨 exec 缓存用例另行运行通过。
- 安装库的八类独立 ARM 工作负载校验和全部正确，回退记录无缺失编码、无监控丢弃。
- 最终四轮冷启动通过：Android 主进程 1992、3844、4960、5587，分别观察
  56.2、52.8、50.3、48.8 秒；每轮主 PID 一致，轮间 force-stop 后无应用进程残留。
  第二轮额外验证回桌面再切回；后续三轮截图有实际首页图片/视频内容。
- 18:50:28 最终复查：主进程 5587、正常 fbns 服务 5842，无孤儿；Instagram 在前台。
  部署后的日志无致命信号、checksum mismatch、FATAL EXCEPTION 或 refused-to-die，
  Android crash buffer 为空。首轮全新缓存启动较慢，不作性能改善结论。

仅修解码的中间候选进入首页，但重复启动暴露上述 fork 锁问题，未作为最终验收。
首版采样脚本的 pidof 曾把孤儿当成主进程，原“全部通过”输出已明确作废；最终脚本
要求主进程由 zygote 创建、PID 全程一致，且 force-stop 后应用进程全部退出。
诊断阶段曾对已确认死锁且父进程已退出的孤儿 5950/22740 单独 SIGKILL；
最终连续启动验收不允许靠手工杀子进程过关。

此前历史日志里的 native setjmp checksum 故障没有在本轮完成独立根因复现；
这里不宣称修复所有历史异常或完成全部运行时锁审计。启动验证不能替代长期使用测试。

## 部署与回滚

2026-09-26 18:45:05 CST 仅更新系统 overlay 中的 `libberberis_arm64.so`：

- SHA-256：`ff75cbca2b503eea9a09cc974d7a80994a31fb654de8a5c70ac10a61852d4dec`
- Build ID：`e050522a27d0ca0b0b3829e148678da0`
- 最终部署备份：`/var/lib/waydroid/deploy-backups/20260926-184503-instagram-final/`
  保存中间 ad3f 解码候选；85 份 profile 归档已下载校验，原记录保留。
- 本轮前 ac2ef 库：`/var/lib/waydroid/deploy-backups/20260926-183153-instagram-decoder/libberberis_arm64.so`。
  完整 SHA 为 `ac2ef342ab62e16d1f08c43c80613ebcc1f428893a9bb053b4a474d95dfac7dc`。

完整回滚应先停止桌面会话和容器，核对上述 ac2ef 文件哈希，再按 DEVICE.md 的库部署
步骤恢复；不要把最终备份中的 ad3f 中间候选误当作本轮前版本。重启桌面会话和容器后
恢复用户选择的 memory=64 MiB、disk=128 MiB、ahead/cache/prewarm/monitor/IR/bundles=1。
这些属性仍不跨 Waydroid 重启持久保存，源默认值没有改变。

没有更新完整镜像，Mesa、Helper、ART/runtime APEX 保留；宿主未重启。旧缓存文件未
删除，新 JIT 库按 build ID 使用独立记录，因此不能直接比较不同 build 的累计命中数。
旧 ac2ef 全应用缺口基线仍是历史基线，本次安装库探针有独立记录，尚无新的全应用基线。

本地原始证据：`logs/instagram-fix-20260926-182036/`，包括 GDB 现场、前后失败/通过
对照、最终库和测试二进制、任务独立补丁、部署备份清单及启动日志。
日志和截图可能含私人应用内容，不随公开文档提交。
