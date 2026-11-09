# 启动预安装排序优化：采样归因、独立测试与部署

已于 2026-10-25 部署并验证运行库 `975c3bb356d68c92f2da428caf05e39627b36c1ee52c0037127335590079c9d1`，替换原 `c867874936a37eec3eee5d7693bd0ee1d8b091cc1afc76c4d88e282001e3734f`。

本轮优先解决采样证实的持久化缓存预安装排序开销：16,384 条候选、有启动历史的七轮中位 CPU 时间从 **37.88 ms 降至 2.68 ms，减少 92.93%**。native bridge 完成了独立成本拆分与异常边界验证，没有以去掉信号掩码恢复来换取速度。返回缓存实验保持默认关闭。

## 1. 将采样热点还原到调用者

沿用 10 月 24 日在正式版 c867 上采集的 UnityMain 启动流程 CPU 样本，使用该版本冻结的未剥离符号，避免与当前构建错配。它不是同场景游戏 FPS A/B，也不能代表所有应用的时间分布。

关键样本位于 `unordered_map::find` 的 `0x1195d4`、`0x1196a0` 等地址。链接器合并相同模板代码后，单看函数符号容易误判具体容器。继续还原调用者 `0x1352b4 / 0x1359cc / 0x135a88 / 0x135564 / 0x135360`，可定位到 **PersistentCodeCache::Impl::QueueModule 的 stable_sort 比较器与 startup_rank.find**。

旧实现为每次排序比较查询两次启动顺序哈希表，同一记录被重复散列、查桶和比较摘要。该段在 cache mutex 内执行，QueueModule 又可能由前台 LoadForExecution 触发，所以不能仅因“预安装是后台工作”就认为排序不会阻塞前台。

证据：[调用者符号化结果](../../logs/bridge-cache-20261025/profile-callers.txt)。原始采样、映射和对应旧库仍保留在上一任务 `logs/return-cache-20261024/` 及宿主备份目录；本轮没有重新采集游戏场景或宣称游戏帧率提升。

## 2. 实际实现

```text
eligible = 仍按原有映射范围筛出的文件顺序索引
if 启动历史为空:
    保留 eligible 的前 K 项
else:
    每个候选只查询一次启动顺序
    ranked = [(顺序值, 原始位置), ...]
    按二元组排序，若超过 K 则只选择最前 K 项
    将被选位置还原成原始索引
```

K 沿用原来的 16,384，不增加新的容量限制；未知顺序的候选仍排在有历史的候选之后，并保持原来的相对顺序。整数二元组的第二项使普通排序/部分排序与旧 stable_sort 的结果完全一致。

- 无启动历史时，全部候选同优先级，直接保留原顺序，不散列、不排序。
- 有历史时，摘要查找从比较器的重复查询变为每候选一次，之后只比较整数。
- 不改磁盘格式、缓存准入、内容校验、映射身份、配置摘要、epoch 检查、入口验证、UID 或服务权限。
- 仍保留原有 worker 分片安装、字节预算和锁顺序。排序仍可能在前台持锁执行，本轮减少其工作量，没有声称已经完全异步化。
- 最大 131,072 个候选时，额外排名数组约 2 MiB，输出索引最多约 128 KiB，均为短期分配；不是常驻机器码配额，也不是进程 RSS 的严格上限。

源码：[排序实现](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_cache_order.h)、[QueueModule 接入](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_code_cache.cc)、[本轮增量补丁](../../logs/bridge-cache-20261025/implementation.patch)。本轮仅五个文件增量，基线已经含此前未提交的优化及默认关闭的返回缓存实验；没有回滚那些源码修改。

## 3. 独立排序基准

在真实 LoongArch Waydroid 上，将新旧算法放在同一测试程序里，固定 CPU 2、交替顺序、七轮。测试使用真实 SHA-256 长度的二进制键及 unordered_map，涵盖 32 / 1,024 / 16,384 / 65,536 / 131,072 候选，各测无历史与有历史两种情况。

每个计时结果都检查输出与旧实现逐项一致；另有乱序输入、重复优先级、空输入和截断边界测试。查找次数单独统计，不把计数器插入计时循环。计时不含共同的输入拷贝、测试断言、磁盘读取及完整模块安装，以下是**排序阶段**的改善。

| 有历史的候选数 | 旧 CPU ms | 新 CPU ms | 减少 | 排名查询次数 |
|---:|---:|---:|---:|---:|
| 32 | 0.0239 | 0.0025 | 89.44% | 440 → 32 |
| 1,024 | 1.7214 | 0.0850 | 95.06% | 31,664 → 1,024 |
| 16,384 | 37.8804 | 2.6785 | 92.93% | 612,514 → 16,384 |
| 65,536 | 111.1328 | 8.5372 | 92.32% | 1,840,868 → 65,536 |
| 131,072 | 218.7623 | 16.6203 | 92.40% | 3,693,250 → 131,072 |

十种组合均改善；无历史时省去了排序，短耗时已接近计时调用本身的开销，不应将该百分比外推到整个启动过程。有历史的 131,072 候选仍需约 16.62 ms，极端大模块仍有继续减少前台工作量的空间。

证据：[七轮原始数据及汇总](../../logs/bridge-cache-20261025/benchmark-results.json)、[基准输出](../../logs/bridge-cache-20261025/order-bench.log)、[测试源码](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/cache_order_loongarch64_test.cc)、[部署性能门槛](../../logs/bridge-cache-20261025/performance-gate.json)。

## 4. native bridge：确认成本，但保留恢复语义

独立 C++ 宿主调用边界测试的七轮中位耗时：

| 路径 | ns/次 |
|---|---:|
| 直接调用相同空工作函数 | 3.21 |
| sigsetjmp 不保存掩码，仅诊断对照 | 13.23 |
| sigsetjmp 保存掩码 | 169.36 |
| 实际 RunHostCallFromGuest，重复一个目标 | 223.40 |
| 实际 RunHostCallFromGuest，轮换 16 个目标 | 299.54 |

这不是整个 JNI/Native Bridge 的总成本，未计入所有客体调度和参数转换。不能把诊断用的“不保存掩码”路径当作可安全上线的优化。独立 strace 跑 10,000 次包装调用，含进程启动共观察到 10,021 次 rt_sigprocmask，支持“每次保存约一次系统调用”的归因；带跟踪的耗时未用于上述基准。

新增真实 SIGSEGV、嵌套代理调用及信号掩码测试证明现有契约：

- 宿主函数正常返回时，它合法修改的信号掩码应保留。
- 宿主函数修改掩码后发生受支持的故障时，应恢复到该次调用入口的掩码。
- 内层故障退出后，外层恢复点仍有效；最终退出不得遗留活动恢复点或阻塞 SIGSEGV。

简单改成 sigsetjmp(..., 0)，或者仅恢复 signal ucontext 中“发生故障时”的掩码，都不等价于调用入口状态。故本轮没有改动 native bridge 的异常路径。轮换目标额外约 76 ns 提示注册表查询还可单独研究，但需要同时审计重注册、线程和 fork 一致性，不能未经验证扩大缓存。

证据：[边界基准](../../logs/bridge-cache-20261025/bridge-bench.log)、[系统调用统计](../../logs/bridge-cache-20261025/evidence/host/bridge-syscalls.txt)、[边界测试](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/host_bridge_cost_loongarch64_test.cc)。这些测试调用实际恢复函数；不是对所有宿主异常与 guest 信号递送路径的穷尽验证。

## 5. 回归与安装验证

- 完整原生套件 **4,060 通过、9 条件跳过**；两项新基准、跨 exec、大 AOT 等另行运行通过。
- >64 MiB AOT：68,159,000 B 生成代码、9 个窗口，按需映射尾窗口成功。
- 私有库冷 JIT/暖 AOT、UID 隔离、内容修改、路径迁移、包代际变化、broker 重启通过。
- 八个编译器生成的独立 ARM64 工作负载，对已部署旧库和冻结候选做三轮对照，结果均正确，稳态变化约 -0.53%～+0.28%，通过 3% 回退门槛。此项关闭代码缓存，作为普通翻译路径的回归控制，不作为排序收益测试。
- 运行库、AOT 工具、SELinux 静态策略、systemimage/vendorimage 构建通过。
- 安装后再次以系统默认运行库执行八个 ARM64 工作负载，全部正确；独立 ARM64 smoke 输出 AOTOK。
- 实际系统 broker 授权 UID 获得只读可执行 AOT FD，其他 UID 被拒绝；broker UID=1000、worker UID=65534 且无 capabilities。fs-verity 不支持返回 95，auto 正常降级。

证据：[完整回归](../../logs/bridge-cache-20261025/evidence/tests/full-native.log)、[大 AOT](../../logs/bridge-cache-20261025/evidence/tests/large-aot.log)、[私有库集成](../../logs/bridge-cache-20261025/evidence/tests/system-test-results.json)、[跨 exec](../../logs/bridge-cache-20261025/evidence/host/legacy-final-cross-exec.log)、[八程序对照](../../logs/bridge-cache-20261025/workloads-summary.json)、[安装后八程序](../../logs/bridge-cache-20261025/evidence/host/installed-workloads.json)、[系统服务授权](../../logs/bridge-cache-20261025/evidence/host/production-probe.json)、[运行库构建](../../logs/bridge-cache-20261025/build-final.log)、[产品构建](../../logs/bridge-cache-20261025/build-product.log)。TEST_MAPPING 已包含整个原生模块，无需新增重复条目。

## 6. 部署、备份与保留状态

本轮开始时 Waydroid 为 STOPPED，正常启动测试会话；通过测试后停止会话做离线备份，原子替换运行库并重新启动。只替换 libberberis_arm64.so，没有安装本轮生成的镜像、SystemUI 或策略。AOT broker/worker 二进制与原版摘要相同。

最终核对 2026-10-25T10:54:57+0800：boot=1、broker running、管理组件常驻，186 个包及 UID 保留；应用数据未清除或覆盖。SELinux 仍 Disabled，fs-verity 默认 auto；memory=64 MiB、disk=128 MiB、install_ahead=1、monitor=0、IR/cache/prewarm/bundles 和多窗口设置全部保留。宿主机没有因本轮部署重启，最终崩溃缓冲区为空。

返回缓存保持默认关闭。新运行库构建标识与配置身份变化会使旧产物不再被误用，AOT/JIT 按原机制重新生成；旧应用库、下载内容和存档保留，未手动清空缓存仓库。首次运行仍可能包含重新编译，不能据本轮基准保证每个应用马上变流畅。

已离线备份：原六组件、完整 overlay 与配置、系统元数据、24 个应用的旧 JIT 翻译缓存。归档在宿主机遍历验证，下载到 Mac 后逐一核对 SHA-256。这不等同完整应用数据镜像；可再生 AOT 仓库未整体归档。摘要见 [备份校验清单](../../logs/bridge-cache-20261025/backup-checksums.json)。

备份及回滚目录：`/var/lib/waydroid/deploy-backups/20261025-bridge-cache/`。先正常停止 noctis Waydroid 会话，确认 STOPPED，再执行其中 `rollback.py` 恢复旧库 c867，然后以 noctis 启动会话并核对原属性。脚本不会覆盖应用数据或缓存。不要直接套用此设备脚本到别的环境。

证据：[部署记录](../../logs/bridge-cache-20261025/evidence/host/deployed.json)、[最终设备核对](../../logs/bridge-cache-20261025/evidence/host/final-check.json)、[候选组件摘要](../../logs/bridge-cache-20261025/candidate-hashes.json)、[回滚脚本](../../logs/bridge-cache-20261025/rollback.py)。设备原始证据位于本次备份目录；开发机记录在 `logs/bridge-cache-20261025/`。源码与文档保留未提交，未提交/推送。

其余翻译优化方向仍应逐项测量。本轮没有实现完整配对返回栈，也没有得到整机、游戏帧率或长期稳定性结论。
