# ARM64 到 LoongArch64 翻译后端评估与实现方案

日期：2026 年 10 月 31 日。对象：当前 Android / Waydroid 使用的 Berberis ARM64→LoongArch64 后端。本文是架构与实施设计，不代表这些新能力已经实现或部署。

**结论：当前后端已经具备实用的局部优化能力，但继续依靠按指令种类增加特例，会限制跨分支、跨循环和混合整数／向量代码的优化。建议保留已有缓存、AOT 装载、运行时和 Lite 后端，新增统一 SSA 中间表示、机器级中间表示、带溢出处理的寄存器分配，以及可重建 ARM 状态的热点优化层。**

“上限更高”在这里指能扩大优化范围、减少重复状态搬运，并能持续加入优化而不破坏异常语义；不是承诺把全部代码压到固定膨胀倍数，也不是承诺某个游戏帧率。现有材料没有证明后端存在“大量正确性错误”，更没有证明它已经达到硬件性能上限。

## 1 先分清之前优化的三个层次

可以把二进制翻译看成三项工作：理解 ARM 指令要做什么；安排如何用龙芯指令完成；保存和找到已经完成的翻译结果。

| 层次 | 当前已有工作 | 解决的问题 | 不能自动解决的问题 |
|---|---|---|---|
| 结果缓存与 AOT | 持久化 JIT 缓存、文件映射 AOT、后台服务、符号绑定、源代码身份校验、失效与发布协议 | 不反复翻译，降低装载开销，允许文件页回收 | 已生成代码中的冗余指令和寄存器搬运 |
| 执行状态缓存 | GPR／SIMD 寄存器缓存，受审计的延迟回写，故障恢复快照 | 减少模拟寄存器在内存中的往返 | 任意控制流中的值合并、统一寄存器分配 |
| 优化与生成代码 | 整数／SIMD／FP IR，值编号、部分 CSE、有限循环与合流、LSX／LBT lowering | 缩短特定热点的执行路径 | 全面的跨块数据流、常规 spill、统一的效果与恢复模型 |

因此，之前的缓存重构不会白做。新优化层应向现有运行时提交质量更好的代码，继续使用同一套已验证的保存、装载和失效设施。AOT 是“何时翻译、怎样复用”，优化后端是“翻译得怎样”；两者可以共享同一优化器。

## 2 评估基线与证据范围

本次核对了开发机当前源码、最新交接记录，以及本地保存的测试与性能记录。15 个核心文件的本地快照和开发机 SHA-256 全部一致，清单见 [源码核对记录](/Users/wuhaichen/Documents/Rosetta2/backend-design-20261031/source-audit.json)。当前交接记录中的已部署运行库为 `83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098`。

这次是源码审计和资料研究，没有重新部署、重新测游戏、修改 GPU 同步补偿或应用数据。以下数值来自上一轮既有测量。

| 样本 | 动态 ARM 指令数／次 | 宿主退休指令／次 | 含相同测试入口的动态倍率 | 静态生成字节／ARM 字节 |
|---|---:|---:|---:|---:|
| 游戏向量热点 e8ecc，去末尾 BL | 19 | 361.007 | 19.00 | 81.58 |
| 连续 32 条 FMA，普通输入 | 32 | 1044.007 | 32.63 | 116.34 |
| 连续 32 条 FCVTZU W,S，普通正数 | 32 | 687.007 | 21.47 | 34.22 |
| 整数搜索，256 次不匹配 | 1544 | 8815.007 | 5.71 | 8.21 |

19 条向量样本的 NOP 对照约为 77.007 条宿主指令；相减后约为 `(361.007−77.007)/19 = 14.95`。这只是粗略排除公共入口成本，不能视为精确的生产环境倍率：不同代码可能有不同的入口、出口和寄存器保存成本。也不能把上述四个样本当成游戏总体指令构成。

最新既有完整回归为 4080 通过、12 条件跳过；独立跨 exec 缓存、大 AOT 和 8 个 ARM 工作负载通过。这证明已测范围内的功能基础，不证明所有 ARM 程序都正确。上一轮部分参考是既有 ARM 参考数据及 GNU／LLVM＋QEMU 生成链，不能把所有测试都说成新的 ARM 真机验证。

证据：[上一轮报告](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/REPORT.zh-CN.txt)、[原始热点对照](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/evidence/hotpath-comparison.json)。

## 3 当前实现真正具备什么与限制在哪里

### 3.1 已有能力不能重复造一遍

| 已有能力 | 源码依据 | 对新架构的含义 |
|---|---|---|
| 冷代码解释、Lite 初级翻译、热点升档 | `translator_loongarch64.cc` 中 `TranslateRegion`、`gear_up`、`enable_self_profiling` | 已有分级基础，新增的是更强的优化档，而不是从零发明分级 |
| 版本化整数值、死中间结果删除、局部 CSE | `arm64_value_ir.h` | 可复用语义和测试；不能声称现在完全没有 IR 或数据流 |
| 有限 phi、边上搬运、循环回边、不变量外提 | `arm64_extended_value_ir.h` | 已有 SSA 风格的局部计划，但不是任意 CFG 的统一优化框架 |
| GPR／SIMD 缓存和受约束的延迟回写 | `PrepareIRInstruction`、`StoreV`、`EmitWritebackSnapshot` | 保留经过验证的状态提交约束，逐步替换表示方式 |
| 浮点环境共享、输入检查复用、区域内冷函数共享 | `MathFpFastVector`、`Finalize` 等 | 新后端不应退回每条 FMA 完整重建环境的实现 |
| 文件映射 AOT、符号绑定、身份与代际检查 | `runtime/arm64/aot/`、`persistent_code_cache.cc` | 保留装载与缓存服务，扩展产物格式和优化档信息 |

### 3.2 结构性限制与直接后果

**一，优化范围依赖特定控制流形状。** `BuildExtendedValuePlan` 要求回跳位于片段末尾且返回片段开头；部分向前跳转、片段外目标会拒绝该计划。已有 phi 和循环处理，但嵌套循环、多出口和更复杂合流无法自然进入同一个统一计划。之后通常降为更短片段或原 Lite lowering。

**二，寄存器不足时缺少通用 spill 能力。** 扩展值计划使用 9 个整数分配槽、7 个向量分配槽；这之外还有独立的 7 个 GPR／5 个 SIMD 架构缓存槽，不能误说整个后端总共只有 9／7 个寄存器。分配失败会退出计划，生成端可重试不开不变量外提、缩短片段等。这样能保证可运行，却容易在复杂热点恰好需要优化时失去跨指令复用。

**三，分配器与发射器通过手工约束耦合。** `allowed` 位图描述哪些寄存器会被访存、分支、flags、FP 临时逻辑破坏；部分整数值为穿过 FP 操作而暂存到空闲 LSX 槽。机制本身并非错误，但新增 lowering 必须同步维护这些隐含契约，优化覆盖面越广，核对越困难。

**四，状态恢复仍主要围绕固定架构缓存。** `PendingRecoveryExit` 记录 guest PC、脏 GPR／SIMD 位图和 FP 环境状态；扩展值计划在访存等检查点发布可观察定义，使旧恢复机制保持权威。它支持当前优化，却不直接描述“某个 ARM 寄存器的值在任意虚拟寄存器、spill 槽或常量中”。不先扩展恢复模型，就很难放心延长值的存活范围。

**五，FP IR 主要描述效果，仍交给原指令发射器处理。** `FpIRInsn` 保留原编码，不做浮点重关联或死 FP 删除；这是合理的正确性限制。问题在于输入分类知识、FPCR／FPSR 效果、临时寄存器和快慢路径没有统一纳入同一套数据流，优化主要靠一个个已审计片段扩展。

**六，代码体积和热路径成本混在同一生成框架内。** 现有浮点慢函数已在区域内共享，但向量兼容实现仍逐 lane 展开，区域之间也可能复制兼容逻辑。逐站点的状态提交、恢复出口、重开 FP 环境仍有体积成本。共享这些代码可以改善体积，却不一定减少正常路径的退休指令。

**七，bundle 是打包，不等于全局优化。** `lite_translate_bundle.cc` 将分别由 `TryLiteTranslateRegion` 编译的代码段组合，第二入口保留自身 prologue。默认窗口限制为 1024 字节、最多 16 个入口，累计代码阈值 64 KiB 对后续拼接生效。它有装载和覆盖收益，但不会自动把多个区域变成跨入口寄存器分配的整体。

**八，生成逻辑集中。** `lite_translate_region.cc` 当前有 12,383 行，里面同时处理指令语义、寄存器缓存、分析、FP 兼容、故障出口、调用和代码发射。文件大本身不是性能证据；这些职责的交叉才是后续优化验证成本较高的原因。

上述是可定位的架构限制。是否分别占游戏 CPU 时间的 5%、20% 或更多，现有数据不足，必须用第 10 节的统计补齐；不能凭源码形状编造占比。

### 3.3 首先值得测量的剩余开销

| 候选 | 当前证据 | 预期改善方向 | 尚未证明的部分 |
|---|---|---|---|
| 完整 Q 存储直接使用 LSX | 当前 `ReadVectorHalves` 拆分后执行两次 `StD` | 减少向量到 GPR 的搬运 | 对齐、跨页故障、部分写入和内存类型兼容后，哪些场景可替换 |
| FP 值分类传播 | 当前只对未改写且已验证的输入复用部分检查 | 减少重复分类与跳转 | 真实热点的重复率以及收益能否覆盖新增控制成本 |
| 更统一的寄存器分配 | 架构缓存与值分配分开，存在复制和压力回退 | 减少状态往返与片段切分 | 热点受压力回退影响的动态比例 |
| 共享冷函数与恢复模板 | 区域内已共享，跨区域仍有重复 | 降低 RX 体积、编译量和冷页占用 | 对实际指令缓存、启动和帧时间的收益 |
| 扩大热点 CFG | 当前仅接受受限控制形状 | 保留循环变量和跨块信息 | 额外编译、spill、代码增长是否抵消收益 |

源码入口：[扩展值计划](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/source/lite_translator/include/berberis/lite_translator/arm64_extended_value_ir.h:102)、[计划失败与重试](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/source/lite_translator/arm64_to_loongarch64/lite_translate_region.cc:12263)、[恢复出口](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/source/lite_translator/arm64_to_loongarch64/lite_translate_region.cc:3125)、[Q 存储](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/source/lite_translator/arm64_to_loongarch64/lite_translate_region.cc:11497)。

## 4 成熟系统提供的经验与选型

### 4.1 可借鉴的部分

| 一手资料 | 明确说明的机制或经验 | 本项目应采用的启示 |
|---|---|---|
| [QEMU Translator Internals](https://www.qemu.org/docs/master/devel/tcg.html) | 块直接链接、状态特化、host PC 到 guest PC 映射及失效处理 | 控制流连接必须和状态恢复、源映射失效一起设计 |
| [QEMU TCG IR](https://www.qemu.org/docs/master/devel/tcg-ops.html) | 区分临时值生命周期，helper 可声明状态读写／副作用性质 | 将 helper 的影响显式建模，避免每次都全量保存状态 |
| [FEX PassManager 源码](https://raw.githubusercontent.com/FEX-Emu/FEX/main/FEXCore/Source/Interface/IR/PassManager.cpp) | 独立优化 passes、IR 检查以及寄存器分配的组织方式 | 每个优化可验证、可关闭、可观察，降低相互影响的排查成本 |
| [FEX 2212 官方记录](https://fex-emu.com/FEX-2212/) | 直接生成寄存器访问 IR；当时因 JIT 开销默认关闭 multiblock | 中间表示要直接表达重要事实；更大的区域不必然改善体验 |
| [HQEMU 原始论文](https://www.iis.sinica.edu.tw/papers/dyhong/18239-F.pdf) | 快速翻译与后台优化结合，研究热点 trace 和编译开销的取舍 | 保留轻量层，让高成本优化只作用于有回报的热点 |
| [LLVM constrained FP](https://llvm.org/docs/LangRef.html#constrained-floating-point-intrinsics) | 显式约束舍入环境及浮点异常行为 | 不可把 ARM FP 直接当作默认环境下可自由变换的浮点表达式 |
| [LLVM StackMaps](https://llvm.org/docs/StackMaps.html) | 记录值在寄存器、栈、常量中的位置；高层含义由运行时解释 | 需要我们自己的 guest 状态映射，而不只是知道宿主栈布局 |
| [LoongArch ELF ABI](https://loongson.github.io/LoongArch-Documentation/LoongArch-ELF-ABI-EN.html) | 保留寄存器和调用约定 | 分配器必须建模固定寄存器及调用破坏集合 |

这些是设计依据，不是性能预测。HQEMU 的论文测试架构、软件年代和基准与当前 Android 游戏不同，其倍数不能套用。FEX 的 x86→ARM64 设计也不能直接搬成 ARM64→LoongArch64。

### 4.2 三种路线的取舍

| 路线 | 优点 | 主要代价 | 建议 |
|---|---|---|---|
| 持续扩充现有 Lite 特例 | 短期容易复用验证，适合局部优化 | 状态与寄存器约束不断交叉，复杂 CFG 仍难处理 | 保留为稳定快速层及小范围修正 |
| 自研 GuestIR＋MachineIR＋龙芯后端 | 可直接表达 guest 异常、FP、LBT 和运行时 ABI，逐步迁移 | 需要实现并验证分配、效果链、恢复及控制流分析 | **主方案** |
| 全面接入 LLVM 作为新后端 | 大量现成优化与机器代码基础设施 | guest 内存／异常／FP 不会自动正确；编译耗时、集成和恢复支持需实测 | 小型原型比较，暂不作为整项重构前提 |

LLVM 官方 StackMaps 文档当前列出的支持架构为 X86_64、PowerPC、AArch64、SystemZ，没有列出 LoongArch。这不是对本地 LLVM 21 所有实现细节的最终判定，但足以说明：不能把龙芯上的 stackmap／patchpoint 当作已经可用的接入条件。必须针对本地固定版本检查代码、构建最小用例并验证恢复；缺失部分需自行实现或选择另一方案。[支持列表](https://llvm.org/docs/StackMaps.html#supported-architectures)

LLVM ORC 提供并发编译等设施，却不会替项目定义 ARM 状态、映射代际或代码失效语义。现有 AOT 服务已具备大量相关运行时工作，不建议只为了采用 LLVM 而替换服务。[ORC 设计](https://llvm.org/docs/ORCv2.html)

同样，LLVM 的 constrained FP 并不等于完整的 guest 指令级异常协议：其文档明确不保证浮点异常的次数和顺序。即使选择严格模式，仍需由本项目约束 guest 观察点、NaN 规则和故障边界，不能把这一部分交给通用优化器后就视为解决。[LLVM FP 异常语义](https://llvm.org/docs/LangRef.html#constrained-floating-point-intrinsics)

## 5 目标架构

```mermaid
flowchart TD
    S[经过身份校验的 ARM 代码快照] --> D[共享解码和语义描述]
    D --> L[现有 Lite 快速层]
    D --> G[GuestIR 控制流与 SSA 值]
    P[热点及退出统计] --> G
    G --> O[受效果和恢复约束的优化]
    O --> M[LoongArch MachineIR]
    M --> R[寄存器分配和溢出处理]
    R --> E[代码发射与状态恢复表]
    L --> A[统一翻译产物接口]
    E --> A
    A --> C[现有 JIT 缓存和文件映射 AOT]
    C --> V[身份复核与安全发布]
    V --> X[执行]
    X --> P
    X --> F[故障或特化失败时重建 ARM 状态]
    F --> L
```

术语说明：IR 是供优化器使用的中间表示；CFG 是代码各段之间的跳转图；SSA 为每次写入建立一个新值，分支合流用 phi 选择来源；spill 是寄存器不足时把少量值暂存到专用内存；状态恢复表说明退出时怎样恢复出正确 ARM 寄存器和执行位置。

### 5.1 分级与 AOT 的关系

保留现有解释器和 Lite 的两档行为，作为整体的低成本执行基础。本文把新增强优化器称为 **Tier 2**，不要求改名或删除现有 `gear_up`。

Tier 2 从较小的单入口区域开始，先支持普通直线代码、菱形分支和单循环，再扩展至多出口和嵌套循环。未知间接跳转、系统操作、复杂调用先正常退出；不得因为优化层暂不支持而把已能运行的 Lite 区域变成失败。

AOT 与 JIT 使用同一 GuestIR、MachineIR、指令选择和正确性规则，但编译预算不同。普通 AOT 可继续生成 Lite 质量代码；有可信热点画像的 AOT 再生成 Tier 2。不要对所有 ELF 字节进行重优化，也不要假定所有函数边界、代码／数据边界都能从剥离符号的二进制准确恢复。

### 5.2 第一版优化范围

优先覆盖当前真实热点涉及的整数地址计算、比较分支、完整 Q load/store、基础 SIMD、FMA／FMUL 以及 FCVTZS／FCVTZU W,S。对尚未迁移的操作，可以结束区域回到 Lite，或通过具有明确效果声明的保守桥接；不能在新 IR 内把旧发射器当作没有寄存器破坏的黑箱。

目标应是把大量执行时间接入统一优化路径，而不是第一版支持全部 ARM 指令。热点覆盖率必须按执行频率加权，不能仅报支持了多少 opcode。

## 6 核心模块的详细设计

### 6.1 统一 GuestIR

第一层 IR 保留 ARM 的可观察语义，不急着把一条 FMA 拆成几十个低级操作。这样优化器既知道值的来源，也知道哪些行为不能删除或移动。

建议的最小结构如下，名称是拟议接口，不是现有代码：

```cpp
struct RegionIR {
  SourceDependencySet source_dependencies;
  BlockId entry;
  Vector<Block> blocks;
  Vector<Value> values;
  Vector<StateSnapshot> snapshots;
};

struct Instruction {
  Opcode opcode;
  Type type;
  ValueList inputs;
  ValueList outputs;
  EffectInputs effects_in;
  EffectOutputs effects_out;
  GuestLocation origin;
  Optional<SnapshotId> state_before;
  Optional<SnapshotId> state_after;
};

struct StateSnapshot {
  GuestLocation resume;
  ValueId x[31], sp;
  ValueId v[32];
  ValueId nzcv, fpcr, fpsr;
  Optional<ValueId> exclusive_monitor;
};
```

`GuestLocation` 至少包含模块内偏移、源代际和原始指令位置；输出产物使用可重定位标识，不直接固化当前进程地址。运行时其他架构状态按迁移的指令类别扩展；未建模的系统状态访问直接结束区域。

具体约束：

1. X 与 W 是同一个架构寄存器的不同视图，写 W 明确执行高 32 位清零。SP 和 ZR 使用不同身份，不能以“编号 31”混用。
2. V 寄存器以 128 位位串为基础表示，标量清零、lane 插入、部分保留必须显式表达。S／D／Q 视图不能创建彼此独立的存储。
3. 用 `ReadGuestState` 建立入口值；区域内更新 guest→SSA 映射，不为每次架构写入生成内存 store。
4. 出口和恢复快照是值的真实使用者。即使计算结果之后被覆盖，只要某个可观察点需要旧值，该值就不能作为死值删除。
5. CFG 显式列出后继、前驱和终结指令。计算可达性、支配关系、循环和 live-in／live-out；phi 输入必须对应具体前驱边。
6. 首版用简单、可验证的 SSA 构建算法，先完成 CFG 再放置／修剪 phi。不要把通用控制流继续编码成“线性扫描中遇到某个特例”。

快照不应每条指令复制整份大结构。可以保存增量映射并驻留去重，最终生成紧凑只读表；在诊断模式展开成完整状态供人工核对。

### 6.2 显式效果与优化合法性

“结果一样”不代表指令可以随意移动。访存可能故障，FP 会更新 FPSR，helper 可能接收信号或调用游戏代码。

建议区分下列效果域：

| 效果域 | 首版处理 | 允许扩展的方向 |
|---|---|---|
| guest 内存 | 按原程序建立保守顺序；load/store 均标记宽度、对齐、排序与故障点 | 有证据后对非别名访问优化 |
| fault／可观察顺序 | 关联 guest 指令边界与状态快照；阻止不合法投机 | 可证明非故障的纯计算可调度 |
| FP 环境与状态 | FPCR 版本、FPSR 累积和读取／清除显式化 | 在观察点之间延迟合并状态 |
| NZCV | flags 值与每个消费者显式关联 | 只计算需要的条件，选择 LBT 或直接比较 |
| 原子与屏障 | 单独 opcode 和排序约束，首版保守 lowering | 经 ARM／LoongArch 内存模型核验后优化 |
| 外部 helper／系统／回调 | 根据效果摘要提交状态；未知 helper 为完整边界 | 对已审计纯 helper 缩小保存集合 |

单一全局效果链容易实现，但会把所有优化都串行化；第一版可以保守使用，再将内存、FP、flags 拆为独立域，同时保留跨域的 guest 可观察顺序。**既不能一开始假装这些域互不相关，也不能为了方便永远全量 flush。**

每个 helper 增加稳定的描述表：参数／返回类型、读取和写入的 guest 状态集合、host clobber、是否访存、是否故障、是否重入、是否改变映射、是否可能不返回、FP 环境要求。未知项一律按完整边界处理。QEMU 的 helper 属性说明了这种区分的价值，但这里的具体表应依据本项目调用点逐个审计。[TCG helper 语义](https://www.qemu.org/docs/master/devel/tcg-ops.html#helpers)

### 6.3 状态恢复与信号

恢复描述应由 IR 快照开始，经过指令选择和寄存器分配，最终落为：

```text
CodeVersion + host_pc_offset -> RecoveryRecord

RecoveryRecord:
  guest_resume_offset
  before_or_after_instruction
  GPR / SIMD / NZCV / FPCR / FPSR locations
  spill frame descriptor
  host FP environment state
  access substep / completed-effects information where required

Location:
  ExistingThreadState | HostGPR | HostVector | SpillSlot | Constant
```

第一版避免通用表达式重计算，只支持已存值、寄存器、spill 和常量。后续可以添加经过验证的无故障整数重建表达式；不重做可能产生不同舍入／状态的 FP 运算，也不重新读取 guest 内存来“恢复”旧值。

实现顺序：

1. 在影子模式生成恢复描述，实际仍使用旧机制，比较两者描述的 guest 状态。
2. 为新层的每个可能故障的 host 访问绑定明确的 pre-state；成功后才使目标 guest 值成为新版本。
3. 每个 guard 的失败出口绑定明确的恢复位置；失败后从该位置进入兼容路径或 Lite，不能从区域开头重放已生效的 store。
4. 从受控故障恢复扩展至正常 side exit、helper 和异步信号的安全交付点。
5. 验证正确后，才减少为了旧缓存恢复协议而做的中途 publish。

同步访存故障必须在具体指令处恢复。异步信号沿用现有 pending 机制，在定义好的边界交付；不强求第一版任意宿主 PC 都可立即转成 guest 边界。循环回边和长直线路径需要有界的信号检查，避免一个无限热循环永久推迟信号。`SIGKILL` 等不可屏蔽行为不由这种 guest 延迟机制接管。

多次 host 访问对应一条 guest 指令时，区分寄存器提交和内存已生效部分。已经执行的写入不能靠恢复寄存器撤销；不得假设 Q store 或 pair store 天然是事务。保留现有已验证行为，扩展或合并访问前，依据 ISA 允许的故障／部分写入行为设计用例。

恢复 trampoline 在使用临时寄存器前先保存需要的原值，不能边覆盖寄存器边读取恢复来源。恢复表与代码版本绑定，读路径不依赖可能被中断线程持有的互斥锁，不在信号处理路径分配内存。代码和表的退役必须等待仍可能引用它们的线程／信号帧；首版可保守延迟回收。

### 6.4 MachineIR 与寄存器分配

第二层 MachineIR 描述实际龙芯运算和寄存器约束。例如 `VLD128`、`VFMADD_S`、整数位运算、分支、helper 调用；同时保留到 GuestIR 与恢复快照的关联。每条机器操作明确输入、输出、隐式 clobber、固定寄存器、临时数、访存／异常／FP 效果。

LBT flags、FCSR、浮点条件状态也属于隐式物理资源，必须进入依赖与 clobber 描述。不能只跟踪 GPR／SIMD 名称；例如 helper 覆盖了宿主 flags 后，之前暂存于 LBT 状态中的 guest NZCV 就需要已保存值或可验证的恢复方式。

建议采用**带区间切分和 spill 的线性扫描分配器**作为第一版。更高上限不要求立即实现图着色；首先需要的是完整生命周期、固定寄存器约束、回边合流和溢出处理，避免“一个值分配失败导致整段优化失效”。

分配流水线：

1. 固定 CFG 布局与边编号，建立跨块 liveness，phi 的使用发生在前驱边。
2. 建立 GPR 与向量 register class；FPR／LSX 的重叠按实际硬件和 ABI 建模，不按名字视为独立寄存器。
3. 将固定用途、helper clobber 和 scratch 用途转成物理区间约束。
4. 按热度和下一次使用位置选择 spill；常量优先考虑重新生成，循环内高频值尽量保留。
5. 支持在调用／冷边切分区间，避免一个冷 helper 迫使热路径全部保存。
6. 解决 phi 与其他边上 parallel move；拆关键边，正确处理交换环。
7. 为每个恢复点保活其需要的值，然后生成最终 location map。
8. 分配后运行 verifier，检查重叠、未定义使用、spill 初始化和恢复源是否仍有效。

**ABI 迁移分两步。** 第一版继续保留 `$tp`、`r21`、当前 ThreadState／PC 与原架构缓存的专用寄存器规则；新层只使用明确分配给自己的资源。第二步才定义专属 Tier 2 入口 ABI，并在适配桩中保存宿主调用约定要求的状态，让更多内部寄存器参与统一分配。旧层的 `$s0–$s6`、`$vr4–$vr8` 不能在共用代码里直接抢占。

`f24–f31` 的保存要求以及对应向量宽度必须按实际调用约定验证；不能因为多出寄存器就无条件使用。所有 helper、native bridge、CFI、异常退出和回调必须接受同一 ABI 合约。[LoongArch ABI](https://loongson.github.io/LoongArch-Documentation/LoongArch-ELF-ABI-EN.html)

Spill 空间使用每次生成代码激活的专用 host frame，保持栈对齐并登记 frame 描述。禁止占用 guest SP 指向的游戏内存，也不要使用一个不可重入的固定 TLS 数组：信号、native→guest 回调和递归可能嵌套执行。进入／退出、异常跳转、longjmp、fork 和回调路径均要覆盖 frame 生命周期。

初期不跨未知 guest 调用保持任意寄存器约定。先在区域内做好分配，跨区域链接使用规范入口；确认收益后再引入明确的 entry-state signature 与边适配桩。

### 6.5 浮点语义与检查消除

这部分同时决定正确性、动态开销和静态体积，不能只设一个“快速浮点”开关。

首先建立按 opcode／精度／lane／FPCR 模式划分的语义表，列出 rounding、FZ、DN、NaN 优先级与 payload、符号零、下溢与舍入边界、FPSR 状态、转换越界等规则。LoongArch 手册有明确的 NaN 传播顺序，不能仅因两端都遵循 IEEE 754 就认定所有语义一致；应逐操作与 ARM 规则及参考测试对照。[LoongArch 浮点规则](https://loongson.github.io/LoongArch-Documentation/LoongArch-Vol1-EN.html#_non_numerical_result_of_instructions)

实施四层机制：

| 层 | 具体实现 | 可以删什么 | 不可以做什么 |
|---|---|---|---|
| 模式特化 | 入口检查相关 FPCR 位，内部使用已知模式；遇 FPCR 写入退出或重新建模 | 重复读取和解析同一 FP 模式 | 忽略运行中 FPCR 修改，缓存键不区分特化版本 |
| 值分类分析 | 事实绑定 SSA ValueId、精度、lane 掩码和模式版本 | 同一未变值的重复检查 | “上一次是普通数，所以这次 load 也一定是普通数” |
| 硬件快路径 | 通过充分条件的输入使用 LSX；必要时检查结果及状态 | 能证明冗余的防护代码 | 普通输入直接推导普通结果；乘法／FMA 仍可能溢出或产生 tiny |
| 严格兼容路径 | 继续精确处理特殊值，逐步共享实现 | 区域间重复的冷实现 | 合并 FMA 为 MUL＋ADD，或自由重关联 |

分类事实建议使用集合格：可能为零、正规数、subnormal、无穷、qNaN、sNaN；再附有限的符号／范围事实。分支合流取所有输入都成立的知识。只检查 indexed lane 就只产生该 lane 的事实，不能验证整向量。

Guard 成功只证明其谓词。当前检查若拒绝最小正规数边界，优化器必须记录确切谓词，不能把它简化为“finite”而扩大发挥范围。FMA 结果通过了“非 tiny”检查，也不必然证明它有限或排除了所有异常类型。

可在每次赋值后为新 SSA 值重新推导事实，避免维护易失效的“架构寄存器位图”。对运行中 guard，保留成功／失败分支；不能把采样观察替换成静态证明。热点统计只决定是否值得生成特化版本。

FPSR 累积可在没有观察点的片段中延迟合并；在 FPSR 读写、信号交付、故障恢复、未知 helper 和退出时必须可重建。对于未使用结果的 FP 运算，只有同时证明其状态效果也不需要时才能删除；第一版保持不删除。

硬件先算再走结果慢路径时，要隔离临时 FCSR 状态，保留原输入，避免重算时把硬件产生但不应保留的 flags 混入 guest FPSR。这里应复用原先已验证的算法，再改变其状态表示。

### 6.6 共享冷兼容函数

将已有“区域内共享”逐步扩大为“同一运行库内共享”。首批迁移 FMA／FMUL 的特殊值处理以及 FCVTZS／FCVTZU W,S；其余操作按体积贡献排序。

建议分离两个接口：

1. **兼容计算叶函数**：输入是操作数位模式、语义模式，输出是结果位模式与应累积的状态；无 guest 内存访问，不隐式决定 guest PC，不修改任意 guest 寄存器。
2. **调用点恢复与提交**：由当前位置的 state map 负责保存活跃值、处理 FP 环境、提交结果，随后跳到本调用点的正常继续位置。

共享键至少含 opcode、精度、有效 lane、indexed 归一化、FP 模式／语义版本和 host 特性要求；不得仅按“都是 FMA”合并。不能把宿主 C 编译器的普通浮点表达式默认当作严格 ARM 兼容实现，需按位算法、受约束操作或已验证汇编。

AOT 通过现有符号绑定扩展 `HelperId + HelperABI/semantic version`，不把进程中的函数绝对地址写入磁盘。共享函数只映射一次，其字节单列；否则统计会从“每个区域很大”变成“隐藏了共享库体积”的另一种误导。

共享会增加冷调用和参数搬运。验收同时看总 RX 大小、冷路径耗时和特殊输入密集场景；只有冷路径概率低且整体收益成立才默认启用。不能把大幅代码缩小直接换算成 FPS 提升。

### 6.7 访存与向量存储

GuestIR 的访存至少包含地址值、宽度、对齐信息、符号扩展、load/store、原子／排序、回写与恢复位置。初期不要擅自跨 guest store 或未知调用消除 load；二进制程序的别名与并发信息远少于高级语言源码。

当前 Q load 已使用 LSX，但仍可能经过临时寄存器和 cache-aware StoreV。新分配器应将成功的 load 结果直接定义为 SSA 向量值；若后续状态恢复需要被覆盖的旧值，则先让旧值保持可恢复，不能为了少一次 move 破坏故障状态。

完整 Q store 的迁移顺序：先在私有夹具中比较 `Vst` 与现有两个 `StD`，覆盖全部 16 种对齐、跨页权限、首／后半区故障、映射变化和信号；明确支持的普通内存范围后再启用。pair 操作分别验证。若无法证明统一使用 `Vst` 安全，可以保留边界慢路径或现有实现；不要每次添加昂贵检查却未测整体收益。

CPU 内存排序优化属于 ARM→LoongArch 的另一个语义问题，不能用先前 Vulkan GPU 屏障补偿作依据。原子、exclusive monitor、acquire/release 和 barrier 使用独立规则；初期沿用保守实现，后续通过并发 litmus 与 ISA 对照再优化。不同内存模型都较弱，也不意味着指令可直接一一对应。

### 6.8 优化流水线与成本约束

建议第一版顺序：

```text
CFG 构建和验证
→ guest 状态 SSA 化与快照
→ 整数常量／已知位传播
→ 复制传播、纯表达式 CSE、死值删除
→ 保守 CFG 简化与 phi 简化
→ 地址折叠、条件与 LBT 选择
→ FP 模式／值分类分析与 guard 合并
→ 仅对可安全移动操作做循环不变量外提
→ LoongArch MachineIR 选择
→ 有界调度与寄存器分配
→ parallel move、spill、恢复表落地
→ 冷热布局、分支修正、最终验证
```

每个 pass 写出输入／输出不变量、修改哪些效果、如何更新快照。单独可关，失败可退回 Lite。指令选择不要提前展开所有 FP 冷路径，否则通用优化器会在大量几乎不执行的 IR 上浪费时间。

浮点重关联、投机访存、跨未知调用移动、全面自动向量化、循环大规模展开均不进入第一版。连续两条 NEON 指令合成 LASX 也不是默认方向：ISA 特性、异常边界、lane 语义和寄存器压力都可能使其得不偿失。

循环外提必须考虑零次执行、内部 early exit、信号可见状态和寄存器压力。第一版只处理无副作用、不会故障的整数表达式；所有恢复快照仍对应原程序的架构值，不能把尚未执行的架构写入提前提交。

## 7 接入现有运行时与缓存

### 7.1 统一产物接口

在现有 `MachineCode` 与装载流程之上引入版本化描述，不立刻更换底层代码池：

```text
TranslationArtifact
  backend_id / tier / semantic_version
  required_host_features
  guest_entry_offsets + canonical_entry_descriptors
  source_dependencies + source_identity
  hot_code / cold_code
  symbolic_bindings
  recovery_records / guest_host_map
  entry_state_signatures
  compile_statistics
```

默认入口继续使用规范 guest 状态。从同一片段中部进入，必须有自己的入口适配和活跃值初始化；不能直接跳入假设已经执行 prologue 的内部块。第一版只发布根入口，其余 guest PC 继续选择独立 Lite 区域，是可接受的覆盖取舍。

将现有 `TryLiteTranslateAndInstallRegion` 中编译选择与安装部分分离。拟议 `CompileOptimizedRegion` 返回 `Success / Unsupported / BudgetExceeded / VerificationFailed / SourceChanged`；后四种都保留已工作的 Lite 版本，不把优化失败升级为游戏失败。

### 7.2 缓存身份与兼容性

继续使用现有源快照、文件身份、包 UID／代际、runtime Build ID、目标 HWCAP、配置、校验和与失效 epoch。增补 backend／tier、IR 语义版本、恢复表格式、入口 ABI、helper ABI 和影响代码正确性的特化模式。

profile 的更新用于触发新编译，不宜让每次计数变化都使旧代码失效。改变语义假设或生成策略时生成新产物身份；同一 guest PC 可以有规范版和少量带入口 guard 的特化版。限制版本数量，避免多个 FP 模式、入口状态和路径组合造成指数增长。

新格式必须显式升级并拒绝不认识的记录，不能重解释旧字节。失配时自然走现有回退／重建，不清空用户缓存目录。只将真正无效的条目按现有策略淘汰。

AOT 对整个参与优化的源范围建立依赖，包含分析但未发射的部分、读取的常量与入口。不能只校验最后生成了机器码的 ARM 指令，否则分析依赖变化可能让旧代码继续执行。

### 7.3 后台编译与发布

现有持久化预安装与 AOT 后台工作值得复用，但不能假设其中的编译线程已经适合新的高开销优化档。应新增清晰的任务状态：

```text
Eligible → Queued → Compiling → Validated → Published
                     ↓              ↓
                Cancelled       Stale / Rejected
```

编译工作只读不可变代码快照；热线程提交小任务后继续运行 Lite，不等待优化结果。临近发布时重新核对源身份、完整依赖、配置和映射代际；失效任务丢弃，不能覆盖已经发布的新代际。

入口指针切换、恢复表注册、符号绑定与指令缓存同步必须遵循统一发布顺序：先完成依赖与代码准备，使恢复信息可查，再用具备适当内存序的入口发布操作让线程进入。运行中的旧代码及其恢复表不可立即释放。直接链接的入边也必须能撤销或通过有效版本的入口间接访问。

退出时的 epoch 检查不能独自解决所有自修改代码问题；仍须保持当前 guest 写入、权限修改、映射变化和指令缓存维护的拦截与失效协议。增加覆盖区间会扩大失效集合，要相应扩展依赖索引。

首版不做任意机器位置的在线栈替换。新代码从下一次规范入口开始使用。若长期运行的单循环不再返回入口，可在现有有界回边轮询处先提交规范状态、退出重派发，再进入新版本；更复杂的直接 OSR 留到有实测需求时。

### 7.4 编译预算与热点选择

建议以以下参数作为**原型起点**，不是当前设备实测最佳值：单区域最多 16 个基本块／256 条 guest 指令，先只支持单入口可归约区域；每进程最多 1 个 Tier 2 后台任务运行，另设系统总预算；任务队列有界且按热度去重；每个 pass 有节点上限和取消检查。

现有默认 JIT 区域 64 条、配置上限 256 条；新层并不靠简单扩大到几千条获得收益。需要扩大时分别测 64／128／256 条的执行收益、编译尾延迟和体积。

在运行热点与 AOT 后台任务之间建立总 CPU 预算和优先级，不能每个服务各开一个“低优先级”线程后仍把机器占满。检测持续 CPU 竞争、游戏启动或帧时间恶化时，暂停投机任务；已可用 Lite 代码继续执行。

优化任务的粗略准入依据：

```text
预期剩余调用次数 × 预计每次节省时间
    > 编译成本 × 保守系数 + 额外运行时与资源成本
```

预测存在误差，第一版用简单分档、退避和每 PC 编译次数上限。记录真正发布后是否回本，逐步修正阈值。代码占用也参与预算：Tier 2 不能绕过现有匿名 JIT 池限制；文件映射 AOT 的可回收 RX 页、绑定和恢复元数据另列，不能把现有 64 MiB JIT 设置误当成所有 AOT 文件的总上限。

## 8 实施模块与迁移方式

以下为相对于开发机 `frameworks/libs/binary_translation/` 的拟议布局；命名可以随仓库风格调整，职责边界应保持。

```text
optimizing_translator/
  include/berberis/optimizing_translator/
    region_ir.h                 GuestIR / CFG / SSA / effects
    state_snapshot.h            guest 状态与恢复约束
    machine_ir.h                虚拟机器操作与寄存器约束
    translation_artifact.h      产物、版本和入口契约
  arm64/
    frontend.cc                 共享解码器到 GuestIR
    state_builder.cc            guest 状态版本与 phi
    fp_semantics.cc             FP 模式和分类规则
  passes/
    verify.cc
    simplify.cc                 常量、复制、已知位
    value_numbering.cc
    cfg.cc
    fp_facts.cc
    loop.cc
  loongarch64/
    lowering.cc                 GuestIR 到 MachineIR
    register_info.cc            固定寄存器、别名、ABI
    regalloc.cc                 分配、区间切分、spill
    parallel_move.cc
    emit.cc
    recovery.cc
    helper_abi.cc
  tests/

runtime/arm64/
  optimized_compile_queue.cc    有界队列、预算、任务去重
  optimized_profile.cc          热度、退出、拒绝原因
```

现有文件的改动原则：

| 现有位置 | 计划改动 | 保留的接口或行为 |
|---|---|---|
| `decoder/include/berberis/decoder/arm64/` | 共用解码结果与语义描述，增加差分覆盖 | 原 Lite 与解释器解码路径可继续使用 |
| `lite_translate_region.cc` | 提取少量可复用严格语义／helper；保留旧发射器 | Lite 作为回退，不一次性搬空 |
| `translator_loongarch64.cc` | 分离编译选择与安装，加入 Tier 2 可选入口 | 冷阈值、既有升档、解释回退 |
| `runtime_primitives/translation_cache.*` | 产物版本、元数据注册、发布与退役扩展 | 现有所有权、失效与并发协议 |
| `runtime/arm64/aot/{compiler,format,loader,runtime}.cc` | 新格式、编译档与恢复表，复用优化核心 | RX 文件映射、RW binding、身份校验 |
| `guest_signal_handling.cc` 与恢复运行时 | 新层恢复描述的查找和 trampoline 接入 | 同步故障和 pending signal 的原合约 |
| `runtime_library_loongarch64.cc` | Tier 2 入口／退出适配和 frame 支持 | 保留 ABI、CFI 和回调要求 |
| 各级 `Android.bp`、`TEST_MAPPING` | 独立库与测试目标，feature gating | 常规产品构建可复现 |

不把全部新优化继续塞进 `LiteTranslateParams` 的布尔列表。为新层建立版本化 `OptimizerOptions`，最终规范序列化后进入产物身份；老缓存键保持原顺序与解释。运行期开关只用于有意义的阶段或排错，不为每一行优化增加永久选项。

## 9 分阶段交付与验收

每一阶段应有可单独构建、验证和回退的交付物。下面的工时只是熟悉当前工程的一名开发者的规划量级，不是承诺；恢复、并发和测试硬件可能显著延长工期。完整通用后端应按数月项目安排，不能把它当成几次指令替换。

| 阶段 | 交付内容 | 主要依赖 | 退出条件 | 规划量级 |
|---|---|---|---|---|
| P0 基线与可观测性 | 热点成本拆分、拒绝原因、版本化 dump、复现集 | 当前稳定库 | 能解释主要热点时间与代码体积去向，保留原始数据 | 3–5 人日 |
| P1 统一 IR 骨架 | GuestIR、CFG、SSA、效果、快照、verifier、IR 解释执行器 | P0 | 整数／访存／分支子集与参考一致，影子构建不影响执行 | 2–3 人周 |
| P2 恢复和整数后端 | MachineIR、保守分配、spill frame、恢复表、入口 ABI | P1 | 跨页故障、寄存器压力、边移动、信号用例全部通过 | 3–5 人周 |
| P3 向量与严格 FP | Q load/store、基础 SIMD、FMA／FMUL／FCVT、分类事实、冷 helper | P2 | 当前热点与特殊值矩阵通过，正常／异常输入均有性能结果 | 2–4 人周 |
| P4 热点运行时和 AOT | 异步编译、版本发布／退役、缓存格式、文件映射、预算 | P2、P3 | 跨 exec、大 AOT、源码失效、并发／回调／fork 压测通过 | 2–4 人周 |
| P5 覆盖与受控扩展 | 多出口／嵌套循环、entry adapter、有限调度和 profile 引导 | P4 实测 | 目标工作负载收益稳定，启动与帧尾延迟不退化 | 持续迭代 |

P1–P4 的顺序工作约为 9–16 人周，再加基线和扩展；实际工程时间取决于恢复问题和指令覆盖。部分基础接口可交错开发，但不能跳过恢复验证直接上线更激进的分配。

### 9.1 第一批可执行变更单

| 编号 | 工作项 | 完成后的可检查结果 |
|---|---|---|
| B01 | 冻结当前源码、构建身份与热点输入；整理已有失败记录 | 重复运行能得到同一 guest 输出，数据版本明确 |
| B02 | 扩展 `TranslationMetrics`，记录计划拒绝原因、入口／热体／冷体／恢复体字节 | 给出当前热点的成本清单，不以总膨胀代替细分 |
| B03 | 拆分编译选择与安装接口 | Lite 独自通过原套件；生成代码无预期外变化 |
| B04 | GuestIR＋CFG＋SSA＋快照及 verifier | 菱形、多出口、循环和不可支持形状有明确结果 |
| B05 | IR 解释执行器与随机小程序生成器 | 能定位 frontend 错误与机器后端错误，而非只比较最终画面 |
| B06 | MachineIR、物理寄存器表与 clobber 描述 | 指令发射不再通过分配器外的隐式临时寄存器破坏值 |
| B07 | spill、区间切分、parallel move | 压力超过 9 GPR／7 向量槽的受控程序仍可优化执行 |
| B08 | 恢复元数据及 frame 生命周期 | 在每个选定故障点恢复正确 guest 状态，嵌套不覆盖 |
| B09 | FMA／FMUL／FCVT 精确语义与分类事实 | 未变化输入少检查，改写／lane／模式变化必失效 |
| B10 | Q 访问与共享冷函数 | 满足语义的访问少搬运；体积按 shared／per-site 分列 |
| B11 | 热点任务、代际发布和缓存版本 | 编译失效不覆盖新版本，未完成编译不阻塞游戏线程 |
| B12 | AOT、全套回归、性能对照与小范围试运行 | 可逐区域禁用和回退，收益与失败均有记录 |

B02 和 B03 是最合理的起点。它们能决定后续投入顺序，又不会先把游戏运行路径全部换掉。

### 9.2 防止方案无限扩张的停点

P0 若显示大部分帧时间在 GPU 或原生驱动等待，仍可继续改善翻译器，但不应把游戏 FPS 作为首要回报。P2 若恢复表和 spill 使简单热点明显变慢，先解决入口、分配和元数据设计，不扩大 opcode。P3 若新层主要收益仅是冷代码体积，可先把共享 helper 回移到 Lite，暂缓默认切换。P4 若后台优化引起明显卡顿，降低预算或保持离线生成。

LLVM 备选仅做一个有边界的实验：选整数搜索、19 条混合向量块、高寄存器压力循环、带故障的访存四类片段，在同样严格语义、状态恢复和宿主特性约束下比较代码质量、编译耗时、链接／恢复支持。先验证 LoongArch 本地工具链所需能力，再谈接入。只比较纯算术汇编而不承担 guest 状态约束，不能作为替换后端的依据。

## 10 性能测量与验收标准

### 10.1 先把不同指标分开

| 指标 | 计量方式 | 回答的问题 |
|---|---|---|
| 静态代码膨胀 | hot、cold、入口出口、恢复代码、共享 helper 分项字节；元数据另列 | 占用与生成成本在哪里 |
| 动态指令膨胀 | 相同输入的宿主退休指令／原始 guest 路径指令数 | 正常执行多少额外工作 |
| cycles／调用和 ns／调用 | 固定核心，交替新旧，多轮统计 | 指令减少是否转成更短 CPU 时间 |
| 编译与装载成本 | 每阶段 wall time 与 CPU time、队列等待、取消、p95/p99 | 优化是否引起启动／交互卡顿 |
| 每帧 CPU 成本 | 相同帧窗口聚合相关线程 CPU 时间和 PMU 指令，编译线程单列 | 游戏一帧花在哪些 CPU 工作上 |
| 用户体验 | 同场景 FPS、frame time p50/p95/p99、启动时间 | 是否改善流畅度 |
| 内存与缓存 | 匿名代码池、AOT RX 驻留、绑定、恢复表、编译临时峰值 | 是否用更多内存换取局部收益 |

若 guest 指令被 CSE／DCE 消除，分母仍按原程序实际逻辑路径计数，不能只数剩下的 IR；循环必须乘实际迭代次数，条件路径不能简单用区域长度。可以用校验过的块／边计数或参考轨迹重建；精确插桩会改变性能，计数与无插桩性能应分开跑并量化扰动。

PMU 不能凭空提供原始 ARM 指令退休数；它看到的是宿主执行。对采样得到的热点分布应标注估计误差。纯代码静态分类只能给字节／指令分布，不能冒充动态占比。

### 10.2 热点成本拆分

为每个选定热点发出机器码范围和类别标签：真实运算、guest 访存、ThreadState 读写、寄存器搬运／spill、FP 输入检查、结果检查、FPSR 维护、分派／入口退出、helper、信号轮询。静态分布由发射时标记得到；动态分布使用受控路径计数、可用 PMU 采样和分项开关对照交叉验证。

不要求先在游戏所有指令上插桩。优先前 20 个高 CPU 热点，报告覆盖了多少样本权重、哪些成本无法归因。新增记录 `unsupported_control_shape`、`register_pressure`、`unsupported_semantics`、`insufficient_savings` 等拒绝原因，判断新优化层究竟能接管多少时间。

### 10.3 具体测量协议

沿用原有固定 CPU、相同输入、新旧交替的微基准协议，保留 NOP／空入口对照，但同时报告未扣除和估计扣除值。至少覆盖正常数、精确零、特殊值密集、不同 FPCR、load/store 边界、低／高寄存器压力与不同循环长度。

游戏使用相同场景、视角、分辨率、画质、帧率上限和操作脚本；预热后做多轮等长窗口，先完成短试验再延长。记录 CPU 频率／温度、后台 AOT 与其他负载；计数 multiplex 或采样缺失要显式记录。GPU 同步补偿和身份保持不变。

上次 19 条向量块 CPU 时间下降 52.44%，不能推断游戏 FPS 也提升该比例。若目标翻译热点占总耗时比例为 p、该部分加速 s 倍，串行近似模型的总加速为 `1 / ((1−p)+p/s)`；实际 CPU／GPU 重叠和帧流水线使这个公式也只能作粗略判断。

### 10.4 建议的工程门槛

以下是拟议验收政策，应先用重复运行确定噪声再冻结，不是已实现收益：

1. 正确性差分零不一致；不以性能收益豁免错误。
2. 所有既有适用测试通过，条件跳过逐项说明；已知偶发失败保留并独立复现，不能反复重跑直到通过后删掉记录。
3. 对新增优化覆盖的热点，cycles／调用应有可重复改善；可先把 ≥10% 作为值得接受额外复杂度的目标，达不到则审查范围和实现。
4. 综合工作负载不能靠几何平均掩盖单项明显退化；建议将超出噪声且大于 3% 的回退作为需解释／默认关闭的门槛。
5. 启动和游戏 p95/p99 帧时间应无显著恶化，后台编译开销与内存峰值受预算控制。
6. 不设“所有指令达到 3 倍”或“游戏必到 30 FPS”的验收项。先测热点覆盖和可消除成本，再设置分类型目标。

## 11 正确性验证矩阵

| 维度 | 必测情形 | 重点检查 |
|---|---|---|
| 整数与 flags | W／X、SP／ZR、进位／溢出、条件选择、边界移位 | 结果、NZCV、零扩展、分支路径 |
| CFG／SSA | 菱形、关键边、多个 phi、交换环、零次循环、多回边、外部进入 | 定义支配使用、边上并行移动、入口初始化 |
| 寄存器压力 | 多于可用槽、GPR／SIMD 混合、跨 helper、冷边 spill | 无 clobber、正确 spill/reload、恢复值保活 |
| SIMD | lane 别名、标量清高位、部分写、2S／4S／2D | 不活跃 lane 与完整 V 状态 |
| FP | qNaN／sNaN、多 NaN 输入、±0、subnormal、最小正规数、极值、FMA 抵消、所有支持的舍入与 FZ／DN | 逐位结果、FPSR、模式变化、guard 失效 |
| 转换 | 正负边界、越界、NaN、非整数、WZR、混合目标寄存器 | 饱和／异常／IXC 与 destination commit |
| 访存故障 | 全部对齐、每个子访问、跨页权限、写回基址、pair 目标别名 | guest PC、故障前状态、已生效内存部分 |
| 异步与重入 | pending signal、altstack、嵌套回调、native→guest、longjmp | frame 生命周期、FP 环境、交付延迟 |
| 原子与并发 | LL/SC、acquire/release、barrier、映射变化 | guest 排序和 exclusive monitor 语义 |
| 缓存与发布 | 编译中换映射、旧任务迟到、版本竞争、fork、卸载／重载、包替换 | 不执行旧来源，不提前回收代码／恢复表 |
| AOT | ASLR、符号绑定、损坏／截断元数据、HWCAP／Build ID 失配、大于 64 MiB 产物 | 拒绝不兼容产物，按原路径回退 |

参考链至少包含现有 Lite、独立 IR 执行器、QEMU 和可获取的 ARM 真机参考。共享解码器的两条路径可能共享同一错误，所以不能只做“新后端等于旧后端”；关键 FP 与异常语义应有独立规格依据和真机样本。没有真机的部分如实标注。

随机测试先限制在可重放的小程序和沙盒内存中。故障测试使用受控页面权限，不对游戏进程随机注入故障。失败样本自动缩小并保存输入、guest 字节、IR、机器码、CPU 特性、FPCR 和版本。

对正常执行和故障恢复分别验证；程序最后寄存器一致，不代表中途信号能看到正确状态。对含多次写入的指令还要检查内存，不能只比 PC 和寄存器。

## 12 风险与明确不做的事情

| 风险 | 处理方法 |
|---|---|
| 新 IR 与旧解码语义漂移 | 共享解码但保留独立参考，逐类迁移，记录 semantic version |
| 寄存器分配收益被入口／spill 抵消 | 小区域与高压力测试并行，先保持规范 ABI，再评估专属入口 |
| 恢复表巨大或冷恢复代码重复 | 增量状态、去重 map、共享模板，同时保留 guest PC 和各处 location 差异 |
| 后台优化抢占游戏 CPU | 统一预算、单任务起步、取消／退避、实测帧尾延迟 |
| FP 检查过度删除 | 事实绑定值版本与精确谓词；结果推导保守；特殊输入单独压测 |
| 区域扩大导致失效与编译放大 | 边界和节点预算、依赖范围计量、profile 驱动 |
| 缓存或发布路径出现旧版本执行 | 发布前复核、入口代际与代码／恢复表共同生命周期 |
| 测试全部通过但游戏收益不明显 | 以动态覆盖率和帧窗口归因决定投入，不追逐样本倍率 |

本计划不恢复此前已停止的 GPU fault 调查，不取消 Vulkan copy 同步补偿，不改游戏 GPU 身份，不启用全局不精确 FP，不清应用数据／缓存，不替换整套系统镜像。执行架构方案本身需要后续实施任务；本文交付的是评估、接口设计、变更顺序和验收规则。

## 13 推荐决策

采用“现有运行时和 Lite 快速层＋独立热点优化层”，把统一 SSA、效果、恢复和带 spill 的分配作为基础建设。先完成 P0 成本归因与 P1 的可验证 IR，再推进 P2／P3；共享冷函数和安全的 Q 存储改进可以作为独立收益交付，但不代替架构工作。

**真正需要改变的是：从依靠一组组手工片段规则保证状态正确，发展为由统一值、效果和恢复描述支撑优化。** 这样才可能长期减少冗余状态搬运、扩大循环和控制流优化，又保留现在已经获得的兼容性与缓存收益。

## 附录 资料与本地证据

外部资料于 2026 年 10 月 31 日查阅。QEMU 与 LLVM 链接为官方动态文档，FEX 源码链接指向当时主分支；后续实施应固定具体提交／工具链版本后重新核对相关接口。未把第三方概述或搜索摘要作为设计结论的唯一依据。

| 编号 | 一手资料 | 采用范围 |
|---|---|---|
| R1 | [QEMU Translator Internals](https://www.qemu.org/docs/master/devel/tcg.html) | 块链接、异常恢复、失效、性能映射 |
| R2 | [QEMU TCG Intermediate Representation](https://www.qemu.org/docs/master/devel/tcg-ops.html) | 值生命周期、helper 效果、局部优化 |
| R3 | [FEX PassManager](https://raw.githubusercontent.com/FEX-Emu/FEX/main/FEXCore/Source/Interface/IR/PassManager.cpp) | 可独立组织与检查的优化流程 |
| R4 | [FEX 2212 官方发布说明](https://fex-emu.com/FEX-2212/) | 编译成本与多块翻译的历史取舍，不代表当前默认值 |
| R5 | [HQEMU 原始论文](https://www.iis.sinica.edu.tw/papers/dyhong/18239-F.pdf) | 分层和后台热点优化的研究依据，不迁移其性能倍数 |
| R6 | [LLVM Language Reference](https://llvm.org/docs/LangRef.html#constrained-floating-point-intrinsics) | 严格 FP 约束，非 ARM 完整语义实现 |
| R7 | [LLVM Stack maps and patch points](https://llvm.org/docs/StackMaps.html) | 值位置描述及支持架构限制 |
| R8 | [LLVM ORC Design](https://llvm.org/docs/ORCv2.html) | 并发编译设施及其与 guest 语义的边界 |
| R9 | [LoongArch Reference Manual Volume 1](https://loongson.github.io/LoongArch-Documentation/LoongArch-Vol1-EN.html) | 宿主 ISA、浮点和内存语义核对入口；不替代完整 LSX 专项验证 |
| R10 | [LoongArch ELF ABI](https://loongson.github.io/LoongArch-Documentation/LoongArch-ELF-ABI-EN.html) | 寄存器、调用与保存约定 |

本地主要证据：

- [15 个核心文件一致性记录](/Users/wuhaichen/Documents/Rosetta2/backend-design-20261031/source-audit.json)。
- [整数值计划](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/source/lite_translator/include/berberis/lite_translator/arm64_value_ir.h:140)。
- [扩展值计划与寄存器分配](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/source/lite_translator/include/berberis/lite_translator/arm64_extended_value_ir.h:102)。
- [FP IR 的效果约束](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/source/lite_translator/include/berberis/lite_translator/arm64_fp_ir.h:26)。
- [主生成器](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/source/lite_translator/arm64_to_loongarch64/lite_translate_region.cc:1044)。
- [区域 bundle](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/source/lite_translator/arm64_to_loongarch64/lite_translate_bundle.cc:12)。
- [当前运行时编译与升档](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/source/runtime/arm64/translator_loongarch64.cc:406)。
- [AOT 编译调用](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/source/runtime/arm64/aot/compiler.cc:193)。
- [现有恢复与信号入口](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/source/guest_os_primitives/guest_signal_handling.cc:202)。
- [当前编译指标定义](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/source/lite_translator/include/berberis/lite_translator/translation_metrics.h:14)。
- [上一轮正确性与性能报告](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/REPORT.zh-CN.txt)。
- [热点 PMU 原始对照](/Users/wuhaichen/Documents/Rosetta2/vector-fp-optimization-20261031/evidence/hotpath-comparison.json)。

现有部分历史说明仍描述“全部 write-through”或旧 AOT 四指令绑定布局；本方案的当前状态判断以 10 月 31 日源码、最新交接与本地验证记录为准，没有将旧文档描述当作现行实现。
