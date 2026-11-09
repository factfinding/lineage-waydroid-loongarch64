# Native bridge 多目标缓存与前台排序等待测量

已部署运行库 `e7f9bbfecce630f29d2f3e6c04813ed9adf4ddc3ab4d987d41d12b78bb95ea9e`，替换 `975c3bb356d68c92f2da428caf05e39627b36c1ee52c0037127335590079c9d1`。最终设备核对时间：2026-10-25T14:08:17+0800。

## 实现与失效语义

原来每线程只记住一个目标，目标交替时都要取得全局注册锁并查 std::map。现在每线程有 64 个直接映射槽，约 2 KiB；地址混合散列只负责选择槽，命中必须同时匹配完整客体 PC 和注册代际。发生冲突或代际变化时，仍在原注册锁内读取权威表。

注册映射更新和代际递增在同一个互斥区完成，release 发布早于翻译调度入口发布；读取者 acquire 检查代际。重新注册同一地址会使其他线程已有槽失效。进入宿主函数前复制 trampoline/argument 二元组，嵌套回调不会改变已选择的调用。既有 fork 锁顺序保留，子进程继承一致快照，之后修改与父进程隔离。

这也补齐了原单目标缓存的重注册边界。普通客体代码失效仍先撤销 TranslationCache 调度入口；本缓存不创建调度入口，不能使已撤销地址重新可执行。失效后重新包装会递增代际。并发重注册与已经开始的调用仍遵循原有生命周期约束，没有新增任意卸载正在执行宿主库的能力。

缓存满/冲突只影响速度，没有新函数数量限制。频繁注册会让槽重新查表，因此不能把稳态基准外推到注册密集阶段。64 槽不是返回缓存，也不是 AOT 容量。

sigsetjmp(..., 1)、正常返回时保留宿主掩码修改、故障恢复入口掩码、嵌套恢复点以及返回客体 PC 的逻辑均保留。没有去掉信号掩码系统调用，也没有开启此前返回缓存实验。

源码：[宿主调用与缓存](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime_primitives/host_function_wrapper_impl.cc)、[边界与并发测试](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/host_bridge_cost_loongarch64_test.cc)、[增量补丁](../../logs/native-bridge-20261025/implementation.patch)。补丁相对本轮开始时已有未提交修改的快照，而不是上游 HEAD。

## 独立收益验证

在真实 LoongArch Waydroid、CPU 2 上，旧 975 版本与候选分别运行相同的 IndependentCostBenchmark；三轮外层交替顺序，每轮内部七轮、每项 300000 次调用。下表为 21 个样本的每次调用 CPU 时间中位数，单位 ns。

| 路径 | 旧版 ns | 新版 ns | 耗时变化 |
|---|---:|---:|---:|
| wrapped-one | 223.36 | 209.42 | -6.24% |
| wrapped-sixteen | 299.38 | 209.45 | -30.04% |

每次均检查调用结果。直接函数及保存信号掩码对照没有相应幅度的变化。测量覆盖 C++ 宿主调用边界，不包含全部 JNI 参数转换、游戏渲染、GPU 或整机耗时，不能直接换算成游戏 FPS。

测试覆盖同地址重新包装、另一线程已缓存的映射失效、256 个目标导致的槽冲突、四读者与并发注册、fork 后子进程重注册隔离；原有真实 SIGSEGV、正常掩码改变、嵌套故障与 fork 持锁测试通过。

证据：[原始样本和汇总](../../logs/native-bridge-20261025/benchmark-results.json)、[性能门槛](../../logs/native-bridge-20261025/performance-gate.json)、[定向测试](../../logs/native-bridge-20261025/evidence/tests/targeted.log)。

## 大模块前台等待

此次测量的是旧持久化代码缓存的 QueueModule 预安装路径，不是系统 broker 的文件映射 AOT 加载器。用正常 Store/校验/catalog 流程生成 131072 条同模块记录和 16384 条启动历史；先等目录索引和预热完成，再从 LoadForExecution 触发排序。未发送映射预通知，刻意覆盖仍会在需求线程排序的情况。

初版夹具在计时后等待全部后台任务排空，耗时过长，已停止该独立进程并修正夹具；生产实现未因此改动。最终夹具记录完前台与重复请求后停止 worker，不等待整批预安装。此前准备和中止记录保留在证据目录。

每种场景七轮：一个请求线程，以及八个同时开始的请求线程；允许 CPU 2/3/4/5。下表均为墙钟中位毫秒；并发的调用时间取每轮最慢请求，锁等待/持锁计数是该轮所有调用的累计，不能当单个线程耗时。

| 请求线程 | 最慢 LoadForExecution | 排序 | 索引临界区持锁累计 | 已计时锁等待累计 | 重复请求 |
|---:|---:|---:|---:|---:|---:|
| 1 | 24.197 | 22.186 | 23.926 | 0.000 | 0.031 |
| 8 | 24.861 | 22.283 | 24.137 | 121.936 | 0.022 |

锁等待计数覆盖 LoadForExecution 初始索引锁及候选查询/排序锁，未穷尽 ResolveMapping 等其他短临界区；完整外层调用计时包含这些时间及其他路径开销。每轮只排序一次，重复请求未增加排序计数。安装预算设为 1 字节以禁止可执行代码发布，需求磁盘等待为 0；这隔离了调度阶段，不能代表默认安装预算下的全部启动成本。

测量选项 measure_scheduling 默认 false，仅由独立测试构造实例时开启；默认不读取计时钟、不输出逐调用日志。没有修改设备监控属性。下一项值得评估的改动是带版本快照的后台排序，提交时复核来源和代际；本轮仅测量，没有悄然改变排序调度或校验方式。

证据：[原始测量](../../logs/native-bridge-20261025/evidence/tests/scheduling-bench.log)、[统计](../../logs/native-bridge-20261025/scheduling-results.json)、[实际前台路径](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_code_cache.cc)、[完整缓存夹具](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_code_cache_test.cc)。

## 验证、部署与保留状态

完整原生套件 **4,063 通过、10 条件跳过**；跨 exec、超过 64 MiB 的 AOT 映射压力、私有库冷 JIT/暖 AOT、UID 隔离、内容与包代际失效测试均通过。八个独立 ARM64 工作负载完成三轮新旧对照，通过 3% 回退门槛；安装后再使用系统默认库验证全部结果。

运行库、测试、AOT 工具、SELinux 策略与系统/供应商镜像构建通过。本轮只替换运行库，不安装镜像、SystemUI 或新安全策略。备份在正常停止会话后完成，随后替换库并恢复 noctis 会话。原 186 个包及 UID、应用数据和原有配置保留；SELinux Disabled、fs-verity 默认 auto、monitor=0、memory=64 MiB、disk=128 MiB、install_ahead=1 等属性未变。宿主机未重启。

运行库身份改变后，旧翻译产物按既有机制失配重建，首次运行可能出现重新编译；没有清空应用数据或手动清空缓存仓库。

备份包括原组件、overlay/配置、系统元数据及应用旧 JIT 缓存，已下载 Mac 并校验摘要；不等同完整应用数据备份，可再生系统 AOT 仓库没有整体归档。宿主备份目录 `/var/lib/waydroid/deploy-backups/20261025-native-bridge/`；停止 noctis 会话并确认 STOPPED 后，可执行其中 rollback.py 仅恢复旧 975 运行库，不覆盖应用数据或缓存。

证据：[完整回归](../../logs/native-bridge-20261025/evidence/tests/full-native.log)、[私有库集成](../../logs/native-bridge-20261025/evidence/tests/system-test-results.json)、[跨 exec](../../logs/native-bridge-20261025/evidence/host/legacy-final-cross-exec.log)、[八程序对照](../../logs/native-bridge-20261025/workloads-summary.json)、[安装后验证](../../logs/native-bridge-20261025/evidence/host/installed-workloads.json)、[最终设备状态](../../logs/native-bridge-20261025/evidence/host/final-check.json)、[备份摘要](../../logs/native-bridge-20261025/backup-checksums.json)、[回滚](../../logs/native-bridge-20261025/rollback.py)。源码与文档未提交/推送。
