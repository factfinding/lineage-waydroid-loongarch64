# 通用整数值 IR、活跃分析与寄存器分配

2026-09-29 15:39 CST 完成实现与部署前验证；2026-09-29 17:06 CST 已部署并验收。

## 2026-09-29 17:06 CST 通用整数值 IR 已部署

按用户要求部署最终验证库 **61369f493a84ab879cabf322f96a64f46a10a8ae5c79fb6b084bc0eaada4ded4**，build ID `3e6eb3c202e26d3ff9f5f8916e677b8e`。
冻结产物 `logs/jit-value-ir-20260929/candidate-verified/`；安装时间17:03:08，
验收时间17:06:23 CST。部署后 **3,968 常规测试通过、2 个 opt-in 跳过**，
独立跨 exec 通过；实际安装库8类ARM负载全部校验正确，8份私有监控记录均对应新build ID。
boot=1，zygote64/surfaceflinger/system_server PID 208/262/476 在验收期间稳定；
zygote64/system_server映射新库且无deleted映射，最终crash buffer为空。
58个固定运行文件、生成启动属性和30包/UID核对通过；
64 MiB/ahead=1/monitor=0、disk=128 MiB及cache/prewarm/IR/bundles=1保持。
本次仅替换Berberis库overlay并重启Waydroid，应用数据、持久缓存、监控记录保留。
完整镜像仍为9月26日；宿主boot ID `62cfecfb-4711-4349-afc1-7f0d0a6d0cae`未变。

回滚目录 `/var/lib/waydroid/deploy-backups/20260929-170259-value-ir/`，旧 **bc7f595d** 库和60份记录归档已下载并校验SHA。
停止noctis会话后，以root运行该目录`rollback-library.py`恢复bc7f595d，再以noctis启动
会话并及时打开UI，恢复同目录`saved-runtime-properties.json`。
证据 `logs/jit-value-ir-20260929/{deploy,installed-full-suite,installed-cross-exec,installed-workloads,deployment-verified}/`。
[实现、部署前性能和边界](BERBERIS_VALUE_IR_20260929.md)。本轮未重跑Geekbench或游戏帧率；
历史提前安装崩溃及应用ANR未作为本轮修复项。源码未提交或推送。

## 本轮实现

在已有热点整数 IR 之后增加值图：每次寄存器定义有独立编号，反向传播活跃性，
删除不会被读取且最终被覆盖的纯整数结果，再按活跃区间分配宿主寄存器。
不读取应用包名、跑分程序身份或特定工作负载标识。相同指令及数据流形态使用相同规则。

实现位于 `frameworks/libs/binary_translation/`：

- `lite_translator/include/berberis/lite_translator/arm64_value_ir.h`：值版本、活跃性、线性扫描分配。
- `lite_translator/arm64_to_loongarch64/lite_translate_region.cc`：收益筛选、值操作发射、最终结果提交。
- `runtime/arm64/value_ir_loongarch64_test.cc`：独立解释器对照、边界与故障验证。
- `runtime/arm64/persistent_code_cache{,_test}.cc`：新参数进入缓存键，优化代码重定位与跨 exec 验证。

这一步覆盖常量、MOVK、无标志 ADD/SUB 立即数、移位寄存器算术/逻辑，以及简单立即数移位。
W 运算维持高 32 位清零；SP 和 ZR 分开建模。所有最终架构定义均视为活跃，不依赖
猜测后继块的使用情况。被覆盖但仍有后续消费者的旧值有独立身份，不会误用新定义。

线性扫描使用九个 caller-saved 临时寄存器：`t3–t8`、`a0–a2`。
`t0–t2` 留作 lowering 临时值，`s0–s6` 固定 GPR 缓存、`s7/s8`、`tp`、`r21`
和 SIMD 缓存规则不变。最后一次使用后的源寄存器可复用给结果，消除部分复制。
过高压力时整段沿用原 JIT lowering；不新增 spill 栈，也不退到解释器。

每段至少四条、单入口、无访存/浮点/标志更新/helper/控制流副作用。
每个架构寄存器的最终定义在其产生处交给已有缓存/写回协议，其余中间值留在分配的
临时寄存器中。所有原指令仍处理原来的标签和初始缓存加载，不把内部分支目标吞掉。
访存前结束值图，现有 dirty snapshot 负责故障状态；分支、helper 和信号协作退出
继续使用原来的同步边界。尚未跨基本块保留分配结果，也没有 PHI、溢出分配或全局调度。

## 控制编译成本

先做不分配图对象的收益检查，寻找死定义、未缓存结果的重复提交及可省略的加载。
没有相应收益的常见缓存 ADD 链直接保留旧路径。构图后还会核对真实固定缓存映射、
初始值复制成本和分配压力。旧 IR 入口同时扩充，允许多个不同寄存器依次产生和消费、
超过七个固定缓存槽的全活跃链进入该检查。

`LiteTranslateParams::enable_value_ir` 默认开启，但只在热点整数 IR 和受限延迟写回
共同开启时有效。微基准可用 `--no-value-ir` 独立关闭。
`value_analysis_ns` 仅计值图/活跃分析/分配，不包含前置筛选；总编译成本使用
`compile_batch_ns / compile_iterations` 比较。缓存 v3 格式未改变，新参数参与键，
库 build ID 也隔离不同编译实现。

## 验证记录

候选库 SHA `61369f493a84ab879cabf322f96a64f46a10a8ae5c79fb6b084bc0eaada4ded4`，
build ID `3e6eb3c202e26d3ff9f5f8916e677b8e`。完整常规套件 **3,968 通过、2 个 opt-in 跳过**；
其中跨 exec 测试随后单独开启执行，子进程 3 次磁盘命中、queued=written=0，guest/host
地址均与父进程不同。标准 23 项微基准及 perf 采集完成。新增 7 个值 IR 专项及一个
磁盘重定位专项通过；这 8 项已包含在常规套件总数中，不重复计数。

专项覆盖：所有 GPR/SP、NZCV、FPCR/FPSR、SIMD 和最终 PC 与解释器及关闭值 IR 的
JIT 对照；160 个随机程序，每个 48 条随机数据流指令，16 种初始状态，两种 LBT
设置；W/X MOVK 和移位边界；别名、旧值、内部入口、压力拒绝、真实 PROT_NONE
读写故障与 SIGUSR1 后协作循环退出。真实信号 fixture 不代表完整 guest 信号 ABI 已验证。

开发过程保留在 `logs/jit-value-ir-20260929/`。早期值图版本在无收益 ADD 链上增加约
14% 编译耗时，促成本轮前置筛选。随后专项测试发现全活跃链未通过旧 IR 入口，
已补入口判断；该失败及修正后结果均保留，不混入最终通过统计。

## 性能

五轮同一二进制 `--no-value-ir` 开关对照，固定 CPU 0，每轮 100 万次执行、300 次编译。
负数表示耗时减少。12 项执行时间均通过 3% 退化门限。

| 序列 | 执行耗时变化 | 生成字节：关闭→开启 | 编译耗时变化 |
| --- | ---: | ---: | ---: |
| `ir_value_dead` | -64.59% | 552 → 56 | -34.57% |
| `ir_value_chain` | -79.56% | 724 → 380 | -29.98% |
| `ir_value_alias` | -57.29% | 564 → 212 | -29.11% |
| `ir_value_live` | -74.52% | 796 → 668 | +7.02% |
| `ir_register_live` | -78.65% | 1396 → 128 | -42.96% |
| `ir_register_constants` | -64.20% | 536 → 88 | -3.74% |
| `ir_writeback_gpr` | +0.04% | 296 → 296 | +4.55% |
| `ir_writeback_memory` | +0.03% | 932 → 932 | +3.44% |
| `ir_simd_mixed` | -0.04% | 600 → 600 | +0.97% |
| `ir_fp_live` | -0.08% | 15240 → 15240 | +0.62% |
| `mixed` | +0.08% | 9136 → 9136 | +0.33% |
| `fp_span_fma_s` | -0.20% | 25836 → 25836 | -0.06% |

前六项是构造的数据流形态，不能当作实际应用平均收益。全活跃链没有死定义，主要省去
重复加载；其编译成本增加约 7%。无收益 ADD 链依然有约 0.62 μs（4.55%）编译成本，
相比开发中构图后才拒绝时的约 14% 已减少，但没有归零。其他原始数据与离散程度见
`logs/jit-value-ir-20260929/ab-verified/{runs.jsonl,summary.json}`。

三轮冻结候选库对已安装 `bc7f595d` 基线，使用相同 ARM ELF。8 类 ARM 负载所有
结果正确；7 个开源负载的输出均与 LA64 原生参考一致。以下是稳态耗时变化：

| ARM 负载 | 变化 | 开源负载 | 变化 |
| --- | ---: | --- | ---: |
| `decimal_parse` | +1.32% | `montecarlo` | +0.04% |
| `hash_bytes` | +2.22% | `lu` | -0.12% |
| `rle_expand` | +0.96% | `fft` | +0.01% |
| `pointer_chase` | +0.05% | `IndirectAddressing-dbl` | -0.10% |
| `vector_mix` | -0.17% | `ControlLoops-dbl` | -0.04% |
| `float_dot` | +0.02% | `bullet-ragdolls` | +0.79% |
| `indirect_calls` | +1.43% | `lzma` | +0.35% |
| `atomic_update` | -0.58% | — | — |

这些负载均未超过 3% 的稳态退化门限，也未表现出明显整体提速。每个开源案例包括
一次 LA64 原生参考进程，以及 baseline/candidate 各三次进程；每进程三次结果，
共 147 份数值结果（其中 ARM 对照 126 份）。稳态统计排除每进程第一次调用。
首轮、最小/最大值和完整输出保存在 `workloads-verified/` 与 `open-source-verified/`；
未将初次调用波动解释成稳态收益或确定根因。

## 使用与局限

复现步骤见 [tests/value-ir/README.md](../tests/value-ir/README.md)。先构建库、测试和
microbench，运行完整正确性与独立跨 exec，再做同二进制开关对照，以及候选库对
已安装基线的真实 ARM 负载比较。性能测试使用私有库目录、固定 CPU 和交替顺序；
独立进程关闭持久缓存，检查新生成代码，不修改全局设置。

本轮是后续扩大 IR 和寄存器分配的基础。FP/访存之间的较长区域、跨热点分支保留状态
尚未实现；没有新的游戏帧率或 Geekbench 实测。构造序列上的大幅收益不能换算成
应用整体加速。此前普通向量浮点 FPCR/FPSR 语义限制和历史应用问题仍按已有记录处理。

## 产物与设备状态

权威冻结产物为 `logs/jit-value-ir-20260929/candidate-verified/`：发布库、匹配符号、
测试二进制和 microbench。`candidate-verified-sha256.json`、`candidate-notes.txt` 记录身份；
`source-before/`、`source-after/`、`source-sha256.json` 与 `task.patch` 分离本轮修改和原有
未提交工作。`candidate-first/`、`candidate-graph/`、`candidate-prefilter/` 是历史实验，
不得当作最终通过产物。产品目录与最终候选一致。

部署前私有验证期间，设备仍安装bc7f595d，见`verification.json`历史记录；当时未重启或清理。
后续用户授权部署后，已于17:03:08安装61369f49并重启Waydroid，现状和回滚路径
以上方部署记录为准。最终结果为`deployment-verified/result.json`；部署前证据不作追溯修改。
本轮未清理应用数据、持久缓存或监控记录，未提交或推送源码。
