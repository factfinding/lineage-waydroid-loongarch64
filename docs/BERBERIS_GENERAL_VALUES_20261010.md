# 通用值 IR 优化（2026-10-10）

本轮实现五类通用优化，按指令及数据流决定是否采用，没有应用名称、跑分软件或地址特判。
已于 2026-10-10 20:53 CST 部署 `8332b6aa…`，20:56 完成部署后验收；
10 月 8 日 seamless overlays 保留。部署和回滚记录见文末。

## 实现与约束

1. **浮点环境跨整数和访存复用。** 一次线性扫描标出同精度浮点操作之间已审计的纯整数、
   普通整数访存指令。进入内部入口、改变精度、helper 或其他未审计操作时结束区段。
   访存故障出口保存是否有活动浮点环境，在原有架构状态恢复后提交 FPSR 并恢复宿主 FCSR。
   整数临时分配保持浮点环境所用寄存器。FP 异常、NaN 和非规格数仍走既有语义路径。
2. **公共整数表达式与循环不变量。** 局部表达式表以操作、宽度、移位和源值版本为键。
   只有已有架构寄存器仍持有相同值时才改为复制。store 不使纯整数事实失效，load 使目的
   版本失效，其他副作用保守重置。提前检查活跃性，跳过死定义及只有常量/立即数 ADD 的片段；
   遇到两个活跃的非平凡表达式即可结束提前检查，进入值编号。
   单循环中纯、非故障且来源不变的计算可移到循环前的临时寄存器；架构状态仍在原指令位置
   发布。寄存器不够时重试不提升的分配计划。不对浮点/内存做 CSE、重排或 fast-math。
3. **寄存器压力下保留部分优化。** 只有分配因压力失败才按减半长度尝试前缀，尝试次数有界。
   片段出口通过既有缓存/架构 home 发布值，后续片段重新分配。没有新增宿主栈 spill 区域、
   helper ABI 或恢复协议；极小、无收益及仍不能分配的部分沿用原 JIT。
4. **循环中的条件前向汇合。** 单个末尾回边指向片段开头时，允许其内部有条件前向边。
   相同版本保持分配，不同版本经缓存/home 协调。上一轮写入、第一次迭代前值、跳过的定义
   及故障状态保持精确。仍不接纳任意 CFG、前向无条件跳转、从外部进入片段中部等形态。
5. **减少编译扫描。** 复用节点解码的 FP/控制信息；前缀计数代替每个值逐条扫描 clobber；
   按首次使用建立输入链表，代替分配/发射阶段逐指令扫描所有值。保留旧扫描方式作等价对照。

寄存器规则不变：值临时使用 t3–t8/a0–a2、vr17–vr23，受 clobber 掩码限制。
固定 GPR/SIMD 缓存、r21、tp、s7/s8 和 callee-saved FP 寄存器仍不参与此分配。
浮点环境共享与扩展值分配仍是按形态选择的两条路径，不是任意 FP/控制流的统一全局分配器。

`LiteTranslateParams` 的五个默认开启开关为 `enable_value_cse`、`enable_value_splitting`、
`enable_loop_joins`、`enable_fp_bridges`、`enable_fast_value_analysis`，均纳入持久缓存配置标识。
CSE 开关同时控制循环不变量提升。微基准 `--no-general-optimizations` 一次关闭五项。
公共节点元数据和发射输入链表同时存在于开关两侧；旧版本二进制对照用来补充编译成本比较。

## 复现与测试范围

构建库、runtime tests、microbench，最多 `-j8`。完整流程和命令位于
`logs/jit-general-20261010/validate-final.py`；测试入口说明位于
[`tests/extended-values/README.md`](../tests/extended-values/README.md)。

新增测试涵盖随机表达式/覆盖、SP/ZR 和 W 零扩展、存取别名、循环双路径、压力拆分、
首轮与后续迭代真实故障、共享 FP 环境恢复，以及磁盘重定位。
可移植值计划测试还在 x86 上用 ASan/UBSan 对照执行调度和原始指令数据流。
宿主信号测试不等于完整 guest signal ABI 验证。

性能采用相同二进制五轮交替开关、原已部署库的独立 ARM 负载对照，以及原生 LA64 开源
程序的输出校验。所有候选库通过私有 `LD_LIBRARY_PATH` 选择，不修改应用的库映射。
测试保留原始数据和失败结果；构造序列的加速不能等同于 Geekbench 或游戏帧率提升。

## 产物与正确性

最终构建库 SHA-256 `8332b6aa70e931ad5d6af022bdcf8310d44471c5639016b19e2abbc7ccfd959f`，
build ID `56e7434c1f588bc2e84e3e38d06042cc`。构建日志 `build-9.log`，源码增量
`source-delta.patch` 和逐文件摘要 `source-sha256.json` 均位于本轮日志目录。

该构建完整设备测试 **3,992 通过、2 个 opt-in 跳过**；单独跨 exec 通过，child
`hits=3, queued=0, written=0`。ASan/UBSan 的 5 项可移植随机/调度测试通过。
标准 23 项微基准和 perf 采集通过。

早期私有测试中，FP 区段标记扩展到整数节点后触发过 SIMD 选择器断言，已修正节点判断；
另有不变量输入被过度固定、导致计划退回的断言失败，已修正仅在循环前使用的输入生命周期。
`narrow-1/`、`narrow-2/` 和后续通过日志全部保留。它们未用于系统部署。
这不涉及历史原神 warm-start 崩溃的修复。

## 最终性能验证（2026-10-10 20:40 CST）

相同可执行文件、CPU 0、五轮交替、每项 1,000,000 次执行/300 次编译。
16 项输出校验相同，全部通过执行耗时 3% 退化门限。负数表示耗时减少。

| 场景 | 执行耗时变化 | 代码字节（关→开） | 编译耗时变化 |
| --- | ---: | ---: | ---: |
| `ir_general_cse` | -37.94% | 1016→356 | -29.25% |
| `ir_general_pressure` | -25.90% | 484→288 | +8.44% |
| `ir_general_join_loop` | -46.47% | 296→300 | +2.39% |
| `ir_general_fp_memory` | -36.63% | 18592→17652 | -0.27% |
| `ir_cross_memory` | -0.10% | 2328→2328 | -8.50% |
| `ir_cross_fp` | -39.80% | 17700→17524 | +0.29% |
| `ir_cross_branch` | +0.03% | 660→660 | -18.56% |
| `ir_cross_loop` | -0.51% | 256→256 | +2.29% |
| `ir_value_chain` | -0.11% | 380→380 | +7.96% |
| `ir_value_dead` | +0.00% | 56→56 | +1.47% |
| `ir_writeback_gpr` | +0.28% | 296→296 | +2.85% |
| `ir_writeback_memory` | -0.12% | 932→932 | +1.76% |
| `ir_simd_mixed` | +1.94% | 600→600 | +4.04% |
| `ir_fp_live` | -0.22% | 15240→15240 | +0.41% |
| `mixed` | +0.07% | 9136→9136 | +3.01% |
| `fp_span_fma_s` | -0.00% | 25836→25836 | -0.04% |

编译分析优化并不意味着每个片段编译都更快：公共表达式分析和压力拆分仍有代价。
无重复表达式长链约 +8%，压力用例约 +8%；死定义片段约 +1.5%。
单独对照已部署版本二进制，跨访存/分支计划编译耗时分别 -16.22%/-21.88%，
长链 +7.06%、死定义 +1.79%、普通循环 +6.37%。该附加试验只用于编译成本比较：
执行仅 10,000 次，短片段的执行测量不用于性能门限或加速结论。
新增循环用例生成代码 296→300 字节，不能只以体积判断运行收益。

8 类编译器生成的 ARM 负载，1100 次预热、每次 20,000 次计时、五轮交替，
校验全部一致，稳态变化 -0.13%～+0.26%，整体持平。
7 个开源程序每组原生 LA64 输出作为校验基准，候选/旧库三轮交替，147 条输出记录全部匹配。

| 开源负载 | 稳态耗时变化 |
| --- | ---: |
| `montecarlo` | +0.31% |
| `lu` | -0.16% |
| `fft` | +0.01% |
| `IndirectAddressing-dbl` | -0.01% |
| `ControlLoops-dbl` | -0.04% |
| `bullet-ragdolls` | -0.00% |
| `lzma` | +0.16% |

没有新的 Geekbench 或游戏帧率结果。构造形态上的收益不能外推到整个应用。

早期短采样 `before-admission/workloads-verified/` 未通过门限，原始数据保留；
随后加长采样并增加轮次。`before-admission/` 和 `before-liveness-admission/` 是历史产物，
包含编译分析条件逐步收紧前的测试，不能代替最终产物或只择其中有利数字。

## 部署前设备状态（2026-10-10 20:40 CST 历史记录）

权威冻结产物 `logs/jit-general-20261010/candidate-verified/`，验收清单 `verification.json`。
源文件副本、SHA、增量补丁及各阶段原始日志均保留。本轮未提交或推送源码。

设备恢复 SSH 连接时 Waydroid 为 STOPPED；本轮以 root 启动服务，以 noctis 启动会话和完整 UI
用于私有测试。结束时 boot=1，session/container RUNNING，宿主 boot ID
`f63e03e1-ec72-491b-aa48-deae6115c125` 在验证期间未变。
实际安装库仍为 `0d0fbccac2a479e67a6839592047474abc717f0826e640c63f125c98494d514f`。
64 MiB/ahead=1/monitor=0 及其他 Berberis 属性与本轮开始一致。
没有部署镜像或库、清理应用数据/持久缓存/监控记录/部署备份，10 月 8 日九个 seamless overlays 保留。
最终 crash buffer 归档为 `crash-after.txt`，其中包含本轮早期私有测试的断言失败；不能称其为空。

当时后续部署需要为 `0d0fbcca` 新建回滚备份；9 月 29 日的回滚脚本恢复的是更早的 `61369f49`。
部署校验必须认识九个 seamless overlays 加 Berberis overlay 的现状，不能复用只允许一个 overlay
的旧校验假设。未验证本轮库在原神/Geekbench 的整应用体验。

## 已部署及验收（2026-10-10 20:56 CST）

按用户要求，20:53:50 将上述冻结库安装到 Berberis overlay 并重启 Waydroid。
20:56:57 验收完成，实际安装 SHA 为 **8332b6aa70e931ad5d6af022bdcf8310d44471c5639016b19e2abbc7ccfd959f**，
build ID `56e7434c1f588bc2e84e3e38d06042cc`。

- 部署后 3,992 项常规测试通过、2 个 opt-in 跳过；单独跨 exec 测试通过，子进程复用已有缓存。
- 实际安装库的 8 类 ARM 负载校验正确；8 份私有监控记录均对应新 build ID，
  JIT 拒绝、缓存解释入口和证据丢失均为 0。正常冷执行跳过计数为 25,279，不代表缺失指令。
- boot=1，session/container RUNNING；zygote64/surfaceflinger/system_server PID 为 206/251/479，
  在验收期间稳定。zygote64/system_server 映射安装库且无 deleted 映射，重启后最终 crash buffer 为空。
- 68 个运行文件、10 个 overlays、31 项运行属性及 30 个第三方包/UID 核对通过。
  九个 seamless 文件逐项 SHA 不变；多窗口 true，64 MiB/ahead=1/monitor=0、disk=128 MiB、
  cache/prewarm/IR/bundles=1 均保持，启动配置无需补设运行属性。
- 宿主 boot ID `f63e03e1-ec72-491b-aa48-deae6115c125` 未变，完整镜像仍为 9 月 26 日版。
  应用数据、持久缓存、原监控记录和旧部署备份保留；清理范围仅本轮私有测试上传。

新回滚目录：`/var/lib/waydroid/deploy-backups/20261010-205344-general-values/`。
旧 **0d0fbcca** 库和监控记录归档已下载并逐项校验 SHA，启动配置也已备份。
需要回滚时先以 noctis 停止会话，以 root 运行此目录的 `rollback-library.py`，再以 noctis
启动会话并及时打开 UI，按 `saved-runtime-properties.json` 核对属性。脚本只恢复 Berberis，
不修改九个 seamless overlays。不要用 9 月 29 日脚本代替本轮回滚。

证据位于 `logs/jit-general-20261010/{deploy,installed-full-suite,installed-cross-exec,installed-workloads,deployment-verified}/`。
`verification.json` 是 20:40 的部署前记录，部署后以 `deployment-verified/result.json` 为准。
源码未提交或推送；本轮没有新的 Geekbench 分数或游戏帧率结果。

