# Berberis 持久缓存后台维护优化

更新日期：2026-10-11 16:21 CST。**已部署并完成部署后验收。**

安装库 SHA-256 `5f5be52ae9d623f35d048dcbe7043b67b600808505aa0ddd25628cc0d7cc097b`，
build ID `9b4241d28d098c819fbcc70f2e4f6be3`。权威产物是工作区
`logs/jit-cache-maintenance-20261011/candidate-final/`，完整哈希在其 `manifest.json`。
16:17:42 安装，16:21:03 验收。设备实际安装与冻结产物一致；此前的 `9a8e6a2f…` 已备份。

## 部署与验收

仅更新 Berberis overlay 并重启 Waydroid；完整 system/vendor 镜像仍为 9 月 26 日版本。
部署后 4,010 项常规正确性测试通过、3 项 opt-in 跳过，独立跨 exec 复用通过。
实际安装库的 8 类 ARM 负载校验正确，私有监控记录均对应新 build ID，JIT 拒绝、缓存解释入口、
证据丢失均为 0。另用实际安装库开启持久缓存，运行独立的冷/暖 `vector_mix` 进程，
结果都正确；暖进程日志同时观察到 `persistent-hit` 与 `persistent-preinstall`。
这个功能检查没有作为游戏性能或新一轮微基准对照。

最终 boot=1、session/container RUNNING，框架进程 206/251/463 在验收期间稳定；
zygote64/system_server 映射新库且无 deleted 标记，crash buffer 为空。
69 个运行文件、11 个 overlays、31 项属性和 30 个第三方包/UID 核对通过。
除本轮 Berberis 外文件保持，十个 seamless overlays、多窗口 true、
64 MiB/ahead=1/monitor=0、disk=128 MiB、cache/prewarm/IR/bundles=1 保持。
属性自动恢复，无需额外 setprop；宿主 boot ID 未变，cfg/base.prop/生成的 waydroid.prop 均保持。
应用数据、应用缓存、历史监控记录及所有旧备份保留。

本轮回滚目录 `/var/lib/waydroid/deploy-backups/20261011-161736-cache-maintenance/`。
旧 `9a8e6a2f…` 库、配置和 25 份历史记录已备份；旧库和记录归档下载后逐项校验。
需要回滚时，先以 noctis 停止会话，以 root 运行该目录的 `rollback-library.py`（python3），
再以 noctis 启动 session/UI，核对 `saved-runtime-properties.json`。脚本仅恢复 Berberis，保留 seamless。
前一轮 `20261011-131435-expanded-values` 回滚脚本恢复更早的 `8332b6aa`，不能代替本轮回滚点。

部署证据：`logs/jit-cache-maintenance-20261011/{deploy,installed-full-suite,installed-cross-exec,installed-workloads,installed-cache-smoke,deployment-verified}/`。
本轮部署的 3 项 Android 私有测试上传及 1 项宿主候选上传在验收后清理；不清理应用缓存。
根目录的 `result.json`、`device-final.json` 是部署前证据，当前状态以
`deployment-verified/result.json` 为准。源码仍未提交/推送，实际原神负载收益仍待后续采样。

## 问题与实现

[原神正常场景采样](GENSHIN_CPU_PROFILE_20261011.md)发现缓存后台线程约占 0.43 个逻辑 CPU。
热点是每条持久化任务重新扫描 `/proc/self/maps`，以及频繁重写缓存分片；单独采样窗口中，
该线程 20 秒的内核 `write_bytes` 增量约 736 MiB。本轮优化这两处通用维护成本，没有应用身份特判。

1. **映射校验合批。** `CaptureHotProfileRecords()` 对地址排序，一次扫描收集一批任务。
   每批持久化分别在文件校验前后重新捕获映射与源字节，两次结果必须一致。
   仍逐记录核对设备号/inode、文件偏移、只读可执行权限、完整分析窗口字节，以及打开文件前后
   的大小和时间戳。使用 `process_vm_readv` 处理并发解除映射，不直接解引用源地址。
   不跨批次保存 VMA 权威信息；可写、匿名、跨映射、已删除或变化的源继续拒绝。
2. **延迟合并写入。** 首个任务设置默认 1 秒的合批期限；达到 96 条或原队列预算的 75%，
   显式 drain、正常退出、周期历史落盘时提前处理。原 128 条/2 MiB 队列上限保持，前台不做磁盘 I/O。
   一批任务按分片合并，使同一分片一次替换容纳更多新记录。1 秒是调度合批期限，受后台 I/O
   和其他任务影响，不是持久化完成时间的硬上限。
3. **合并分片小 I/O。** 采用有界 64 KiB 缓冲，连续的旧记录按文件区间读取，小新记录合并写入；
   仍支持替换/淘汰产生的区间空洞。保留 v3 格式、校验和、配额、锁、临时文件、
   `fdatasync`/原子 rename/目录 fsync 流程，不需要清空已有应用缓存。
4. **需求读取优先。** 待写队列处于合批等待期间，需求读取照常处理；跨多个分片写入时，
   每次分片替换之间也检查并处理新到达的需求读取。单次文件校验/分片 I/O 仍不可抢占，
   没有声称完全消除需求等待。

新增后台统计 `mapping_scans`、`shard_rewrites`、`shard_write_bytes`，用于验证维护工作量，
没有在生成代码中加入计数。三个内部 options 可在测试中切换旧维护策略，没有新增应用属性接口。
进程被强杀时可能来不及保存最新待写缓存；较长的合批窗口扩大了这一可选缓存的丢失窗口，
下次会重新编译，应用数据不受影响。

## 最终版本的设备验证

- `m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests berberis_runtime_arm64_loongarch64_microbench` 成功。
- 4,010 项常规正确性测试通过；3 项 opt-in 跳过，其中跨 exec 和维护对照随后分别执行通过。
  本轮未单独运行第三项 `RegionBundleCallWorkload`。
- 新增 7 项正确性用例覆盖批量捕获、权限/映射变化、源变化、同分片合批、带空洞替换、
  待写期间需求读取、首任务期限唤醒和队列压力提前写入；其中一项覆盖多个相关行为。
  现有大分片、损坏、配额、fork/退出、失效和重定位测试也在完整套件中通过。
- 独立跨 exec：父进程写入 3 条；不同 guest/host 地址的子进程命中 3 条，新增 queued/written 都为 0。
  提前安装 3 条记录/4 个入口，分配 8,344 字节。
- 标准 microbench 与对应 `perf stat` 运行完成。没有新增旧版独立二进制性能回归门限的全通过声明，
  [上一轮报告](BERBERIS_EXPANDED_VALUES_20261011.md)记录的短用例限制仍然保留。

## 三轮维护策略对照

使用**同一最终测试二进制**切换旧维护策略和新默认策略，交替运行顺序各三轮。
每轮在私有目录中预填 1,024 条记录，增加约 2,048 个 VMA 来放大映射扫描成本，随后每 20 ms
提交一个新记录，共 256 条，并正常 drain。计时包含提交与维护，不包括预填、编译和最后的重载校验。
每轮结束均重新打开缓存、加载全部 256 条并逐字节比较机器码；六轮全部通过，入队重试均为 0。

以下是三轮各自中位数；这些是合成维护负载，不能直接换算成原神帧率或整应用 CPU 收益。

| 指标 | 旧策略 | 新策略 | 变化 |
| --- | ---: | ---: | ---: |
| 进程 CPU 时间 | 749.8 ms | 212.3 ms | −71.7% |
| 映射扫描次数 | 256 | 12 | −95.3% |
| 分片替换次数 | 251 | 179 | −28.7% |
| 成功分片替换的文件字节 | 24,456,991 | 17,710,122 | −27.6% |
| 读系统调用 | 34,982 | 2,346 | −93.3% |
| 写系统调用 | 5,032 | 535 | −89.4% |
| 内核 `write_bytes` | 24,903,680 | 18,038,784 | −27.6% |
| 墙钟时间 | 5.1246 s | 5.1470 s | +0.44% |

墙钟主要由固定 20 ms 提交间隔决定，末尾正常 drain 也计时；本轮目标是减少维护资源消耗。
`shard_write_bytes` 只累计成功分片替换文件长度，不是全部 I/O；内核 `write_bytes` 也不是 SSD
实际 NAND 写入量。旧策略模式保留原逐记录校验、即时写入和逐记录小 I/O，属于同二进制策略
对照，不是重新部署旧发布库。三项改动的独立贡献未拆开测量。

初版候选 `candidate/` 及其三轮结果保留；随后增加分片写入之间的读取优先处理，重新构建并
完整验证了上面的 `candidate-final/`。最终结论采用 `maintenance-final/`，不要混用初版数字。

复现先运行常规正确性套件，再运行新增的[维护对照脚本](../scripts/run-berberis-cache-maintenance.py)：

```bash
python3 lineage-waydroid-loongarch64/scripts/run-berberis-cache-maintenance.py \
    --binary logs/jit-cache-maintenance-20261011/candidate-final/tests \
    --rounds 3 --output logs/cache-maintenance-new-run
```

脚本只上传私有测试程序并清理自己的上传；不会部署库或修改运行属性。测试使用私有源文件和缓存目录。

## 工作区、部署前设备快照与下一步

相对本轮起点，只修改 binary_translation 的 6 个文件：`runtime/arm64/` 下的
`hot_profile.cc`、`hot_profile_test.cc`、`persistent_code_cache.cc`、`persistent_code_cache_test.cc`，
以及 `runtime_primitives/include/berberis/runtime_primitives/` 下对应两个头文件。
原有 117 个脏/未跟踪源文件已留 SHA 快照，其余 111 个未变；完整任务增量在
`logs/jit-cache-maintenance-20261011/implementation.patch`。源码未提交或推送。
stripped/debug 库的 build ID、加载段与可执行字节一致；测试和微基准哈希也已冻结。

16:12:51 CST 核对设备：安装库仍为 `9a8e6a2f…`；session/container RUNNING、boot=1；
宿主 boot ID `e49a5f58-73a1-43fb-85f5-e27944722431`、LXC init 41110、框架进程
207/258/462 及 11 个 overlays 未变。64 MiB/ahead=1/monitor=0、disk=128 MiB、
cache/prewarm/IR/bundles=1 保持。未部署、重启或清理应用数据/缓存/旧备份。
清理了 9 项本轮测试上传（含两个私有跨 exec 目录），两个维护脚本上传另已自动清理。

完整证据：`logs/jit-cache-maintenance-20261011/`，最终结果以 `validation-final.json`、
`standard-final/`、`cross-exec-final/`、`maintenance-final/`、`device-final.json` 和 `result.json` 为准。
部署后仍需在原神的缓存填充与热缓存窗口分别采样，核对真实缓存线程 CPU、I/O 和需求命中等待；
本轮没有新的游戏帧率数据，也没有把历史启动崩溃作为本次修复项。
