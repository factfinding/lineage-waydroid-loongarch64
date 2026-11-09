# 跨访存、浮点及受限控制流的值分配

2026-09-29 19:42 CST完成实现与部署前验证；2026-09-29 19:50 CST已部署并验收。

安装库SHA `0d0fbccac2a479e67a6839592047474abc717f0826e640c63f125c98494d514f`，build ID `4465499366001b8df922749c289e562d`。
权威冻结产物 `logs/jit-extended-values-20260929/candidate-verified/`；源码及产品输出对应此库。
部署前验证保持旧61369f49库、boot和属性不变，历史证据`verification.json`不追溯修改。
用户随后授权部署，当前安装及回滚信息如下。本轮没有新Geekbench分数或游戏帧率结果。

## 2026-09-29 19:50 CST 跨访存/浮点/分支值分配已部署

按用户要求部署最终验证库 **0d0fbccac2a479e67a6839592047474abc717f0826e640c63f125c98494d514f**，build ID `4465499366001b8df922749c289e562d`。
权威产物 `logs/jit-extended-values-20260929/candidate-verified/`；安装时间19:46:40，
验收时间19:50:34 CST。部署后 **3,982常规测试通过、2个opt-in跳过**，单独跨exec通过；
实际安装库8类ARM负载校验正确，8份私有监控记录对应新build ID。
boot=1，zygote64/surfaceflinger/system_server PID 207/249/476 在验收期间稳定；
zygote64/system_server已映射新库，无deleted映射，最终crash buffer为空。
58个固定运行文件、生成启动属性和30包/UID检查通过。
64 MiB/ahead=1/monitor=0、disk=128 MiB及cache/prewarm/IR/bundles=1保持。
本次替换Berberis库overlay并重启Waydroid，应用数据、持久缓存及监控记录保留。
完整镜像仍为9月26日，宿主boot ID `62cfecfb-4711-4349-afc1-7f0d0a6d0cae`未变。

回滚目录 `/var/lib/waydroid/deploy-backups/20260929-194633-extended-values/`，旧 **61369f49** 库及60份记录归档已下载并逐项校验SHA。
停止noctis会话后，以root运行同目录`rollback-library.py`恢复61369f49，再以noctis启动
会话并及时打开UI，恢复`saved-runtime-properties.json`。
证据 `logs/jit-extended-values-20260929/{deploy,installed-full-suite,installed-cross-exec,installed-workloads,deployment-verified}/`。
[实现、部署前性能及边界](BERBERIS_EXTENDED_VALUES_20260929.md)。本轮未重跑Geekbench或游戏帧率；
历史提前安装崩溃及应用ANR未作为本轮修复项。源码未提交或推送。

## 实现与边界

这是通用热点 IR 扩展，不使用应用名、代码地址或跑分用例身份做优化选择。
每次 GPR/SP、全宽向量定义获得独立值编号；存活区间经过普通整数访存、已审计浮点路径、
区域内部条件分支及简单循环回边。分配九个 GPR 临时寄存器和七个 caller-saved LSX 寄存器；
跨浮点/标志计算的整数值只使用经过检查的保留寄存器。既有固定缓存、r21/tp/s7/s8保留规则不变。

访存保持顺序、地址语义及每条故障恢复点，不进行访存消除或重排。在可能异常的访问前，
已产生的架构版本通过既有缓存协议提交，成功后继续使用已分配值。循环在首次进入时初始化
可能写入的缓存槽，所有恢复快照包含整个循环写集合；因此第二轮开头故障也能导出上一轮脏值。
真实 PROT_NONE 测试先复现该边界遗漏，再验证整数/向量、首次/后续迭代的修正。

浮点节点保留 FPCR/FPSR/NaN/denormal 与原慢路径语义，即使结果无用也不删除其效果。
慢入口保存自己的操作数绑定。默认遇到相邻同精度浮点段时保留既有共享环境路径；
通用分配器不以更多逐条环境切换替换它。此处没有扩大未经审计的标量/转换/向量浮点语义，
没有 fast-math，旧浮点覆盖限制仍然适用。

前向汇合保留相同值的寄存器，不同版本从协调后的架构缓存/内存读入。单一回边用并行移动
协调循环入口，包括寄存器交换环，并保留 pending-signal 检查。复杂/嵌套控制流、循环内前向
汇合、外部跳入片段中间、self-profiling循环、helper及未审计指令、寄存器压力过高时沿用原JIT。
未采用新计划的小片段保持原机器码；新增字节对照测试防止无收益入口扩展改变这些路径。
这不是任意 CFG 的全局 SSA 分配器，也未增加通用 spill 栈。

`enable_extended_value_ir` 默认开启，依赖热点整数/值IR、寄存器映射、延迟写回和恢复快照；
前向汇合还需 forward-links。该位加入持久代码配置 key，格式仍为v3，build ID隔离旧产物。
微基准 `--no-extended-value-ir` 可独立关闭，仅影响测试进程。

## 正确性

最终冻结二进制 **3,982项常规测试通过、2项opt-in跳过**。独立跨exec测试通过：
父进程写入3条，子进程命中3次、queued=written=0，guest/host地址均不同。
标准23项微基准/perf完成，新增及相邻32项专项全部通过。

覆盖访存宽度/符号扩展/地址形式/别名；独立ARM浮点前缀与宿主FCSR；
条件分支双路径、标志条件、phi汇合、循环次数与交换、整数/浮点/访存混合循环；
真实内存异常、后续迭代恢复、异步SIGUSR1及pending-signal退出；持久缓存重定位及慢入口绑定。
向量独立汇合另验证FP-span关闭组合。信号专项使用host handler设置pending，不等于完整guest信号ABI验证。

## 五轮同二进制开关对照

每项1,000,000次运行，300次编译，CPU0固定；中位数。负值代表耗时下降。
对照双方均保留上一版整数值IR，仅候选开启本轮扩展。校验值一致，全部通过3%执行退步门限。
构造序列收益不代表整个应用同比提速，代码字节包含故障/慢路径；部分编译和代码体积增加必须一并考虑。

| 用例 | 执行耗时变化 | 生成字节（旧→新） | 编译耗时变化 |
| --- | ---: | ---: | ---: |
| ir_cross_memory | -65.58% | 2276 → 2328 | +32.04% |
| ir_cross_fp | -0.36% | 18096 → 17700 | -21.47% |
| ir_cross_branch | -21.67% | 724 → 660 | +36.28% |
| ir_cross_loop | -21.72% | 240 → 256 | +22.49% |
| ir_value_chain | +0.21% | 380 → 380 | +2.57% |
| ir_value_dead | +0.53% | 56 → 56 | +2.92% |
| ir_writeback_gpr | -0.04% | 296 → 296 | +5.26% |
| ir_writeback_memory | -0.06% | 932 → 932 | +2.88% |
| ir_simd_mixed | +0.14% | 600 → 600 | +7.07% |
| ir_fp_live | -0.23% | 15240 → 15240 | +5.46% |
| mixed | -0.09% | 9136 → 9136 | +3.07% |
| fp_span_fma_s | +0.07% | 25836 → 25836 | +4.25% |

## 更大工作负载

以下对照冻结安装基线61369f49，三轮交替执行。8类ARM负载全部正确；7类开源负载与LA64原生
参考一致（147份结果），两组均通过3%稳态退步门限。首次调用包含冷启动/JIT开销，单独列出。

| ARM负载 | 稳态耗时变化 | 首次调用变化 |
| --- | ---: | ---: |
| decimal_parse | +0.61% | -0.02% |
| hash_bytes | +0.37% | -5.11% |
| rle_expand | +0.82% | -1.05% |
| pointer_chase | -0.15% | +1.05% |
| vector_mix | +0.01% | -25.14% |
| float_dot | +0.00% | +1.45% |
| indirect_calls | -0.67% | -0.59% |
| atomic_update | -0.83% | +3.91% |

| 开源负载 | 稳态耗时变化 |
| --- | ---: |
| montecarlo | -0.03% |
| lu | +0.12% |
| fft | +0.13% |
| IndirectAddressing-dbl | +0.04% |
| ControlLoops-dbl | +0.05% |
| bullet-ragdolls | -1.35% |
| lzma | +1.09% |

## 复现与保留证据

[验证操作与开关](../tests/extended-values/README.md)。源码项目为
`lineage-waydroid-23.2/frameworks/libs/binary_translation`；主要实现位于
`arm64_extended_value_ir.h` 与 `arm64_to_loongarch64/lite_translate_region.cc`。
构建 `libberberis_arm64`、runtime tests、microbench，最大 `-j8`，最终构建日志 `build-16.log`。

`logs/jit-extended-values-20260929/` 保存 `source-before/`、`source-after/`、`task.patch`、
源码/产物SHA、`narrow-final-2/`、`standard-verified/`、`cross-exec-final/`、`ab-verified/`、
`workloads-verified/`、`open-source-verified/` 和 `verification.json`。
早期候选保留在 `history/`，**不可部署**：第一版指针追踪约+4%退步已通过保留旧小片段路径消除；
后续复查的循环跨迭代异常缺口以 `loop-fault-before/` 失败证据和最终通过测试记录修正。
本轮创建的20个设备私有测试临时路径已移除，本地证据及冻结产物保留；清单见`scratch-cleanup.json`。
没有提交/推送。本轮不是镜像发布，完整镜像仍为9月26日。

当前部署、回滚及验收以本页上方记录为准；直接回滚脚本为
`/var/lib/waydroid/deploy-backups/20260929-194633-extended-values/rollback-library.py`，恢复61369f49。
历史提前安装崩溃及应用ANR不属于本轮修复结论。
