# 2026-10-11 扩展值 IR、浮点统一分配与间接查表优化

2026-10-11 13:14 已按用户要求部署，13:19 验收完成。完整镜像及 seamless overlays 保留。
已部署 SHA256 `9a8e6a2f3e9df7b746a93ef664e0fb95929971382faef4af766241ee82e69530`，
build ID `00cd7e1ab1c45a07d19c3f6ec9c3db1a`。

## 实现范围

1. 扩展低位 MUL/MADD/MSUB、SBFM/BFM/UBFM 的整数值图，表达式身份包含第三操作数版本。
   SIMD 值分配接入整数乘法、SHL/USHR/SSHR、CMEQ/CMHS、ZIP/UZP/TRN、EXT，
   并覆盖原有逻辑与加减节点。新族复用已验证的 LSX 发射器，未加入应用名称判断。
2. 同精度 FP 环境共享与扩展值分配可在同一段内使用；输入检查按分配槽的值版本失效。
   慢路径记录自己的操作数绑定，分支及汇合处正确关闭环境，访存故障沿原快照恢复。
   标量 S/D ABS、NEG 接入完整向量目的值分配；其他标量算术保持原路径。
   不重排浮点运算、不放松 FPCR/FPSR、NaN、非规格数或舍入语义。
3. 跨 FP 的整数值优先使用不被破坏的 a0–a2。额外活跃值可在审计过的 FP 操作前后，
   保存到空闲 vr17–vr23 并恢复；这些槽与向量输入、输出及活跃区间互斥。
   空间不足重试原保守方案，仍没有任意栈 spill 或新的 helper ABI。
4. 有已知来源的条件汇合使用寄存器边搬运，处理并行搬运环；未知版本仍经缓存/home 协调。
   边上的最后使用禁止与前驱末条指令的目的值提前合并。原有架构状态检查点保留。
   支持原有有界条件前向边及单个末尾回边，未扩展成任意 CFG 或无条件前向图分配器。
5. 已有块间直接链接继续使用。间接查表改用 BSTRPICK 提取带标签地址的索引、ALSL 合并缩放加法。
   两级表的实时读取均保留，因此目标失效、更新及 PAC/TBI 处理不变；未新增可变目标缓存，
   也未改变公开/内部入口 ABI。

五个默认开启开关为 `enable_expanded_value_ops`、`enable_unified_fp_values`、
`enable_fp_value_preservation`、`enable_value_edge_moves`、`enable_compact_dispatch`；
全部纳入持久缓存配置身份。微基准 `--no-expanded-optimizations` 可作同一二进制的开关对照。
参数、用法及寄存器约束见 [extended-values 测试说明](../tests/extended-values/README.md)。

## 修正的边界

- immh=0 的 SIMD 修改立即数编码与移位空间重叠，必须继续交给修改立即数解码。
- Q=0 逻辑结果在发布到值寄存器/架构缓存之前清零高半部，不能只事后清零 ThreadState。
- vr0 常量临时在 FP 操作、分支和汇合处失效，不能越过不同路径或其他发射器复用。
- 独立 ARM 浮点结果作为 oracle；旧解释器不是任意浮点位模式的完整参考。
- 边操作数的活跃区间包含前驱末条指令的 FP/flags 临时破坏，不能当作该指令内部已死亡的普通操作数。

## 部署前验证

构建库、runtime tests、microbench，最多 `-j8`。最终常规套件 **4,003 通过、2 项 opt-in 跳过**；
独立跨 exec 缓存复用通过；宿主 5 项 ASan/UBSan 随机值图/循环计划测试通过。
覆盖新整数/SIMD 的随机及别名情况、标量 inactive lanes、FP 特殊值/标志/宿主环境、
寄存器保存、随机条件循环、首轮/后续轮次访存故障、异步信号、带标签及跨子表间接目标、
目标失效后重新读取，以及新开关的缓存身份隔离。

### 性能结果与限制

最终候选证据为 `standard-verified`、`cross-exec-verified`、`host-plan-verified.log`、
`workloads-verified`、`ab-verified`、`open-source-verified`。
标准脚本另完成 23 项微基准与 perf stat。以下百分比均是耗时变化，负数表示更快。

同一 microbench 可执行文件、五轮交替开关、每轮 100 万次：16 项结果校验及 3% 回退门限通过。

| 构造用例 | 耗时变化 | 生成代码字节（关→开） |
| --- | ---: | ---: |
| 乘加与位域链 | -61.46% | 1480→640 |
| 扩展 SIMD 链 | -69.80% | 1116→1128 |
| 跨 FP 寄存器压力 | -1.69% | 5172→4948 |
| 跨分支值 | -22.31% | 660→680 |
| 16 块间接跳转 | -16.56% | 2216→1796 |
| 整数/SIMD/浮点混合 | -65.32% | 8848→8368 |

其余控制用例约 -0.80%～+0.90%。生成代码并非每项都缩小。编译耗时也有取舍：
乘加/位域约 -55%、SIMD 约 -28%，复杂 FP/访存约 +13%、跨分支约 +22%，
FP 场景约 +5%～+7%。不能把稳态执行收益当作编译速度收益。

使用相同 ARM ELF 和 program runner，仅在私有目录交替加载旧/新库，八类编译器生成负载
各五轮、20,000 次调用，全部结果正确且通过 3% 稳态回退门限：

| 负载 | 耗时变化 |
| --- | ---: |
| decimal_parse | -1.54% |
| hash_bytes | -0.04% |
| rle_expand | -0.48% |
| pointer_chase | -1.14% |
| vector_mix | -37.90% |
| float_dot | -0.06% |
| indirect_calls | -15.26% |
| atomic_update | +0.06% |

七个开源负载、三轮、共 147 条结果均与原生 LA64 结果核对通过：Monte Carlo -0.002%、
LU -0.018%、FFT -0.117%、IndirectAddressing -0.092%、ControlLoops -0.182%、
Bullet ragdolls -1.105%、LZMA +0.465%。整体基本持平；不是整应用帧率或 Geekbench 总分。

**独立旧版 microbench 的短控制用例仍未通过 3% 门限。** 早期 17 项旧二进制对照
`previous-final` 有三项超门限；最终候选以七轮、每轮 1,000 万次复查，
`ir_cross_loop` +5.84%、`ir_value_dead` +8.54%、`ir_writeback_memory` +3.19%。
所有校验和正确，未放宽脚本门限，失败证据完整保留于 `previous-controls-long`。

为区分生成代码变化与测量封装，读取了六个私有进程的 JIT 映射，逐指令比较：
三项完整机器码的差异仅为退出 trampoline 的地址立即数；归一化这些地址后字节完全一致，
退出 trampoline 的全部 68 字节也相同。原始映射、反汇编、差异及哈希见 `generated-controls`。
同一二进制的开关对照没有同样退化。这排除了这些用例的 JIT 指令序列变长，
但尚未进一步分离调用封装、ELF 布局/对齐及分支预测的影响，不能宣称三个跨二进制差异已消除。

### 部署前产物与设备状态（12:52 历史快照）

权威候选目录 `logs/jit-expanded-20261011/candidate-verified/`，含库、未剥离库、tests、
microbench 和哈希 manifest；产品输出与候选一致。本轮只改 Berberis 的 15 个源码文件，
相对会话起点的补丁为 `source-changes.patch`，原有 117 个脏/未跟踪文件的起点快照保留。
源码未提交或推送；没有构建或部署新的完整镜像。

设备前后宿主 boot ID `e49a5f58-73a1-43fb-85f5-e27944722431`、LXC init PID 2352、
11 个 overlays 的磁盘和运行挂载哈希、Berberis 属性均核对不变。boot=1，
session/container RUNNING；安装库仍为 `8332b6aa…`。
64 MiB、ahead=1、monitor=0、disk=128 MiB、cache/prewarm/IR/bundles=1 保持。
开头通过 noctis 的 UI 恢复了 FROZEN 容器，没有重启设备/会话。
仅移除了本轮已校验哈希的 24 个私有测试上传文件或目录；应用数据、持久缓存、监控记录、
旧部署备份及 seamless overlays 保留。crash buffer 留有 09:45 的 Settings/Task 空指针记录，
早于本轮 11:44 开始；日志已归档且未清除，不称 crash buffer 为空。

脚本及原始证据位于 `logs/jit-expanded-20261011/`。早期失败及调试记录保留，不代表最终正确性结果。


## 2026-10-11 13:19 CST 扩展值 IR 优化已部署

按用户要求部署 **9a8e6a2f3e9df7b746a93ef664e0fb95929971382faef4af766241ee82e69530**，
build ID `00cd7e1ab1c45a07d19c3f6ec9c3db1a`。安装 13:14:41，验收 13:19:15 CST。
权威产物 `logs/jit-expanded-20261011/candidate-verified/`，源码和产品输出对应此版。
[实现、性能限制及部署记录](BERBERIS_EXPANDED_VALUES_20261011.md)。五类通用优化默认开启；
部署前三个独立旧版短微基准超门限的限制仍保留，没有重新声称整应用性能提升。

部署后 **4,003 常规测试通过、2 项 opt-in 跳过**，单独跨 exec 缓存复用通过。
实际安装库的 8 类 ARM 负载校验正确，8 份私有监控记录对应新 build ID，JIT 拒绝、
缓存解释入口和证据丢失均为 0。boot=1，session/container RUNNING，
zygote64/surfaceflinger/system_server 为 207/258/462，验收期间稳定；新库映射无 deleted 标记。
重启后的最终 crash buffer 为空；重启前的 09:45 Settings/Task 异常已归档，未声称修复。

69 个运行文件、11 个 overlays、31 项运行属性和 30 个第三方包/UID 核对通过。
十个 seamless overlays、64 MiB/ahead=1/monitor=0、disk=128 MiB、cache/prewarm/IR/bundles=1
及多窗口 true 保持。宿主 boot ID `e49a5f58-73a1-43fb-85f5-e27944722431` 未变。
仅重启 Waydroid；完整镜像仍为 9 月 26 日版本，应用数据、持久缓存和历史监控记录保留。
持久 cfg/base.prop 保持；生成的 `waydroid.prop` 唯一语义变化为
`waydroid.background_start=false→true`，来自 CLI session start，已核对宿主生成逻辑。
早期属性读取一次退出 127；等待 Android 启动完成后原有严格核对通过，未再次重启或修改库。

本轮回滚目录 **`/var/lib/waydroid/deploy-backups/20261011-131435-expanded-values/`**。
旧 **8332b6aa** 库、配置、25 份历史记录归档已备份并下载校验；原记录未删除。
停止 noctis 会话后，以 root 运行其中 `rollback-library.py`（`python3`），再以 noctis
启动会话/UI 并核对 `saved-runtime-properties.json`；该脚本仅恢复 Berberis，保留 seamless。
10 月 10 日的 Berberis 回滚脚本恢复更早的 0d0fbcca，不能代替本轮回滚点。
证据 `logs/jit-expanded-20261011/{deploy,installed-full-suite,installed-cross-exec,installed-workloads,deployment-verified}/`。
源码未提交/推送；旧备份均保留，仅清理本轮 3 项 Android 私有测试上传和 1 项宿主候选上传。

## 与应用 CPU 时间的关系

执行已经生成的 LA64 代码与运行 JIT 编译器是两件事。本轮没有运行原神或采集其 CPU 占比，
不能由回退次数或 JIT 覆盖率推断当前占比。应用可以调用 Android 系统服务及原生 LA64 组件，
应用自带的 ARM64 机器码仍走 Berberis。

当前源码的 ART 优化编译器/CodeGenerator 和 nterp 都未支持 LoongArch64，Java/Kotlin 的
Dex 方法主要由 ART 通用 switch 解释器执行；ART 本身是 LA64 原生程序。
这影响 ARM 与 LA64 应用的 Java 部分，与 Berberis 的 ARM 指令回退是不同层次。
`dalvik.vm.usejit=true` 不等于已有可用的 LoongArch64 ART 编译后端。
本轮没有实现 ART JIT/nterp，也不声称解决历史游戏启动崩溃。

源码核对位置（Android 树相对路径）：`art/compiler/optimizing/optimizing_compiler.cc:440`、
`art/compiler/optimizing/code_generator.cc:898`、`art/runtime/interpreter/mterp/nterp.cc:38`。
历史安兔兔 UX 采样见 [2026-09-25 记录](ANTUTU_UX_SAMPLE_20260925.md)，不能当作原神当前数据。
