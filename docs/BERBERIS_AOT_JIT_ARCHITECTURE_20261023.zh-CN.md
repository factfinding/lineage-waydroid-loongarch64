# ARM64 到 LoongArch64 翻译器 AOT 与 JIT 架构方案

日期：2026-10-23。状态：供审阅的设计方案；尚未修改实现、构建候选库或部署。

**目标架构：以 Rosetta 已公开的文件型 AOT、独立翻译服务和进程内 JIT 分工为参考，建设 ARM64 到 LA64 的完整实现。稳定文件代码优先使用可直接映射的 AOT 产物；动态代码由 JIT 补齐。** 编译核心、产物契约、验证、恢复和发布协议共用，底层分别支持 AOT 文件映射和 JIT 代码分配。用户选择以可维护性和扩展性为第一目标；渐进步骤是迁移方式，最终架构不再受现有 64 MiB 记录池和累计提前安装预算约束。第 11 节补全服务、分页、完整性和跨进程共享设计。

## 1 实际基线

本次检查的是远端活动仓库：

`/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation`

分支为 `loongarch64/lineage-23.2`，HEAD 为 `3647dbf15a7350f8a289d9bc262534c4870482af`，工作区有 **117 条已修改或未跟踪记录**。本方案基于工作区文件，不以 HEAD 代表现状。16 个关键文件与本地分析快照的 SHA-256 一致，清单见 [审查基线](/home/noctis/aosp-la64/logs/aot-jit-architecture-20261023/source-audit.json)。另一份 `digitalis-binary-translation/` 不是本次活动实现。

| 能力 | 当前代码情况 | 对重构的意义 |
| --- | --- | --- |
| 分层执行 | 冷路径解释、带计数的 baseline JIT、hot 优化 JIT | 不需要重新发明 JIT 分层 |
| 优化 IR | 整数、内存、SIMD、FP、值分析、前向连接和受限循环 | 应逐步抽离，避免重写导致覆盖率倒退 |
| 状态恢复 | 已有受审核路径的 deferred writeback 和故障恢复快照 | 旧文档“永远全部 write-through”已不能概括当前实现 |
| 持久代码 | 文件来源校验、重定位、恢复点、多入口、磁盘分片 | 是 AOT 产物系统的基础，但目前产物主要来自运行期编译 |
| 提前安装 | 可执行映射通知触发已缓存代码的后台加载和安装 | 是 preload，不等于离线编译 |
| 独立离线 AOT | 所检查的活动翻译器中未找到独立文件输入编译入口与配套构建目标 | 需要新的编译边界和驱动程序 |
| ART 编译 | 与 Native Bridge 的 ARM64 原生代码翻译是不同问题 | 本方案不会自动补齐 ART 的 LA64 优化 JIT/AOT 后端 |

证据：[分层策略](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/translator_loongarch64.cc:500)、[现有优化开关](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/lite_translator/include/berberis/lite_translator/lite_translate_region.h:31)、[恢复快照](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/lite_translator/arm64_to_loongarch64/lite_translate_region.cc:2993)、[后台安装](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_code_cache.cc:927)。

交接文档记载 2026-10-11 的部署验收有 4,010 个常规用例通过；这是历史验证结果，不是本次重新执行的结果。本次完成源码审查和快照一致性核对，没有把该历史数字当作新架构的验收。

## 2 当前完整执行流程

1. Native Bridge 建立客体环境；客体可执行映射登记到 `GuestMapShadow`。映射变更会更新失效代际，并通知持久缓存。[映射登记](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/guest_os_primitives/guest_map_shadow.cc:184)
2. 执行到未翻译入口时，运行时检查执行权限、翻译入口状态和冷计数。符合冷策略时继续解释；需要翻译时取得入口的翻译所有权。[入口处理](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/translator_loongarch64.cc:500)
3. 翻译前先尝试加载已有的优化代码。这里可以从 baseline 请求跳过直接发射，复用此前保存的 hot 代码；多入口记录也能从次入口命中。[前台复用](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/translator_loongarch64.cc:439)
4. 未命中后调用 Lite region/bundle 翻译；baseline 含计数器，hot 模式启用寄存器映射和相应 IR。遇到不支持指令时可重编译已支持前缀，其余交给解释路径。[编译与前缀回退](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/translator_loongarch64.cc:476)
5. 发射结果放入代码池，关联恢复点和分析信息，最后通过 `TranslationCache` 发布入口。baseline 达到热度阈值后请求优化编译。[发布](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime_primitives/translation_cache.cc:162)
6. 可持久化的 hot 代码写入应用私有缓存。下一进程先验证原始字节、文件身份、配置和版本，再重绑定进程地址。后台也可以提前安装已有记录。[保存](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_code_cache.cc:1827)、[重绑定](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_code_cache.cc:1673)
7. 映射、权限或客体指令缓存失效等变化撤销相关翻译；编译或加载过程中失效的结果不能继续发布。[失效协议](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime_primitives/translation_cache.cc:344)

因此，当前主要是：

```text
解释 → baseline JIT → hot JIT → 持久化
                              ↓
下一进程：按需加载 / 提前安装 → 执行
```

真正新增的 AOT 应允许“读取 ELF 文件 → 生成 LA64 产物 → 稍后加载”，生成阶段不需要先执行客体代码。使用以前采集的 profile 选择入口仍然属于 AOT；仅把一次 JIT 的机器码存盘则属于持久 JIT 缓存。

## 3 结构上的主要耦合

| 位置 | 具体事实 | 应建立的边界 |
| --- | --- | --- |
| Lite region 实现 | 一个 12,119 行文件同时承载多种译码、分析、分配、发射、运行时出口和恢复逻辑 | 先拆依赖和接口，再按语义类别移动实现 |
| 指令输入 | IR 构造和发射多处直接使用 `ToHostAddr(pc)` 读当前进程内存 | 不可变代码快照与语义 PC 分离 |
| 目标能力 | 构造 LiteTranslator 时直接 `getauxval(AT_HWCAP)` | 显式 TargetSpec，不以编译机器能力代替执行目标 |
| 直接与间接出口 | 发射器调用全局 `TranslationCache` 获取 slot/table 地址 | 发射符号引用；加载器绑定运行时对象 |
| 参数类型 | `LiteTranslateParams` 混合优化选项、边界、metrics、计数器地址和回调 | 纯编译选项、目标信息、运行时策略分别管理 |
| 前台调度函数 | 同一函数处理映射、缓存、翻译、前缀回退、存盘和安装 | RuntimeCoordinator 编排独立组件 |
| 持久缓存 | 约 2,012 行实现包含序列化、身份校验、异步 I/O、重定位和发布 | ArtifactCodec、ArtifactStore、RuntimeInstaller 分工 |
| 构建目标 | LA64 Lite 模块只在 loongarch64 架构启用 | 独立“产生 LA64 字节”的库，允许以后在 x86_64 构建机运行 |

证据：[直接读取代码](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/lite_translator/arm64_to_loongarch64/lite_translate_region.cc:11678)、[HWCAP](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/lite_translator/arm64_to_loongarch64/lite_translate_region.cc:913)、[运行时跳转表](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/lite_translator/arm64_to_loongarch64/lite_translate_region.cc:2632)、[混合调度](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/translator_loongarch64.cc:401)、[构建限制](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/lite_translator/Android.bp:100)。

这些不是单凭文件长度做出的评价。直接依赖进程地址和运行时单例，使同一套编译逻辑难以在不启动客体环境的情况下被复用；仅把大文件切成几个文件不会解决这个问题。

### 特别需要解决的产物身份

现有 `HostIdentity` 用包含 `TryLiteTranslateRegion` 的 ELF 的 build ID 标识编译和运行时布局，host 引用保存为相对该函数 anchor 的偏移。该保守绑定可以防止跨版本错用；但把代码静态链接进另一个 AOT 可执行文件后，其 build ID、helper 和数据布局可能不同，旧格式不会自然互通。[身份采集](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_code_cache.cc:138)、[缓存键](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_code_cache.cc:1513)、[地址归一化](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_code_cache.cc:1849)

方案需要显式的 RuntimeAbiManifest 和符号编号。初版仍要求与目标运行库精确配对，不能用一个随手填写的版本号替代现有 build ID 校验。跨运行库版本复用是后续单独验证的能力。

## 4 建议的目标架构

```mermaid
flowchart TD
    E["ELF 文件与可选热点 profile"] --> A["AOT 驱动与入口规划"]
    M["运行中代码映射"] --> S["映射验证与不可变快照"]
    S --> J["JIT 策略与编译请求"]
    A --> C["共用编译核心：译码、分析、优化、LA64 发射"]
    J --> C
    C --> U["CompiledUnit：机器码、符号引用、入口、恢复元数据"]
    U --> L["共用加载器：验证、绑定、安装、代际检查、发布"]
    U --> D["产物编码与存储"]
    D --> L
    L --> T["统一跳转目录与执行"]
    T --> X["未覆盖入口与动态代码"]
    X --> J
```

这里的 `CompiledUnit` 是建议的新契约，不是现有已完成的类。

| 模块 | 负责 | 不应依赖 |
| --- | --- | --- |
| Source / Module | 文件视图、映射快照、来源和失效依赖 | 优化策略、机器码安装 |
| Compiler | 译码、CFG、语义效果、分析、分配、发射 | `/proc/maps`、Android 属性、全局跳转表、磁盘 I/O |
| Artifact | 编码、边界检查、兼容性字段、索引 | 客体进程地址、线程计数器指针 |
| Runtime | 地址绑定、代码池、恢复点、入口发布和失效 | AOT 或 JIT 特有的编译算法 |
| Policy / Drivers | baseline/hot 选择、预算、AOT 入口规划、排队 | 指令语义和逐指令发射细节 |

初期保留现有目录和函数作为适配层，避免同时重排文件、改变算法和改变执行协议。编译核心稳定后，再把大文件拆为 decode/effects、region analysis、integer、memory、SIMD、FP、control flow 和 recovery emission。

不要求先完成完整 SSA，也不要求立刻采用 LLVM。现有 value IR 和 Lite lowering 可以共同作为新 Compiler 接口的内部实现；两种编译策略共享合法编码判定和语义效果。

## 5 三个必须明确的接口

以下是设计伪代码，不是已提交的 C++ API。

```cpp
struct CompileRequest {
    CodeSnapshot source;          // 拥有不可变字节；语义地址不等于 bytes.data()
    EntrySet entries;             // 经验证的入口及各自状态契约
    TargetSpec target;            // LA64 ISA、LSX/LBT、目标页与 ABI 约束
    RuntimeAbiManifest runtime;   // ThreadState 布局、helper/data 符号、调用约定
    CompileOptions options;       // 规范化、可序列化、参与兼容性指纹
    CompileBudget budget;         // 指令数、块数、机器码与工作量上限
};

struct CompiledUnit {
    ArtifactCompatibility compatibility;
    SourceDependencies dependencies;  // 包含整个分析窗口，而不仅是发射前缀
    ByteVector code;
    SymbolicRelocations references;    // 不含当前进程指针
    EntryTable entries;                // guest 偏移、host 偏移、覆盖和入口状态
    RecoveryMetadata recovery;         // 故障点、恢复代码与状态提交信息
    UnitProperties properties;         // 质量级别、所需特性、优化假设
};

CompileResult Compile(const CompileRequest& request);
InstallResult ValidateBindInstall(
    const CompiledUnit& unit, RuntimeBindingContext& runtime);
PublishResult Publish(
    InstalledUnit& unit, PublicationToken token);
```

`CompileResult` 应区分完整成功、可用前缀、不支持的入口、预算耗尽和输入错误。支持前缀必须对应一次完整重发射或经过验证的独立产物，不能把失败发射留下的半截缓冲区直接执行。

**CodeSnapshot：** 同一请求的预分析、IR 和发射读取相同字节。AOT 使用 ELF 虚拟地址和模块身份；JIT 使用已捕获的客体地址及映射代际。文件 offset、ELF vaddr、运行时 guest PC、编译器缓冲区地址应使用不同类型，不能互相隐式转换。现有 hot profile 明确保存的是 backing-file offset，不能直接作为 ELF vaddr 使用。[profile 类型](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime_primitives/include/berberis/runtime_primitives/hot_profile.h:17)

**TargetSpec：** 从执行目标导出能力，而不是在 Compiler 内查询编译机器。尤其现有 32 位 LBT 路径使用 ARM 视图，64 位路径还要求 x86 LBT 能力并处理 borrow/carry 差异；不能合并成一个模糊的“支持 LBT”开关。[现有实现](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/lite_translator/arm64_to_loongarch64/lite_translate_region.cc:3435) 初版继续支持已验证的目标组合，不顺带承诺无 LSX 的完整后端。

**RuntimeAbiManifest：** 覆盖寄存器约定、ThreadState 字段偏移、helper/data 符号、恢复协议和 dispatch ABI。跨主机构建不能误用编译机器上的 `sizeof/offsetof`。现有 r21、tp、s8 和映射寄存器保留规则继续有效。

**产物引用：** 从 `kHostAddress` 的任意地址转为明确的 `RuntimeSymbol(id)`、`RuntimeData(id)`、`GuestAddress(module, offset)`、`DispatchSlot(module, offset)`、`DispatchTable` 和可选的 `Counter(id)`。所有会嵌入地址的发射点都必须被审计；无法分类的引用不允许导出。普通 guest PC 和相对地址必须保留 ADR/ADRP、literal load、BL/BLR 返回地址的语义，不能只按字节复制。

**兼容性：** 产物格式版本、编译器语义版本、精确目标运行库身份、Runtime ABI 指纹、编译选项、目标能力和源身份分别保存。初版保留现有严格配置匹配；以后再验证“运行设备能力是 required_features 的超集”等兼容规则。运行时 helper 地址可以重绑定，调用约定变化则必须使产物失效。

**三个独立维度：** `origin = JIT / AOT / PersistentJIT`，`tier = Baseline / Optimized`，`lifecycle = Candidate / Installed / Published / Retired`。来源、优化强度和生命周期不应共用一个枚举。AOT 不天然比 JIT 更优化，AOT 产物也不必无条件被热 JIT 再编译。

## 6 AOT 与 JIT 的具体分工

### 离线 AOT

1. 打开确定版本的 ARM64 ELF 和目标 Runtime ABI 清单，校验格式及可执行段范围。开始时只处理与文件一致的稳定代码；TEXTREL、运行时改写或来源不明的代码留给 JIT。
2. 从精确匹配的 profile、有效 ELF 入口和函数符号建立候选集。对 APK 内直接映射的 ELF，显式换算容器文件偏移与 ELF 内偏移。profile 只提供选择信息，不能授权执行。
3. 从候选入口递归发现可证明的直接控制流，在预算内形成 region。不能因为地址处于可执行段就对整段线性扫描并认定每个字都是指令。未解析间接目标和未发现的入口继续走运行时 dispatch。
4. 调用共用 Compiler，产生一个或多个 CompiledUnit。初版保持现有 region 上限和保守入口状态，不同时扩大优化边界。
5. 编码到版本化 AOT 包，保存源内容摘要、依赖、符号引用、入口索引和恢复信息。生成阶段不执行客体入口、初始化函数或应用代码。
6. 安装或启动时，运行时定位原模块，验证源和目标兼容性，绑定模块 load bias、helper、dispatch slot，安装并发布。没有有效产物就按原有解释/JIT 策略执行。

AOT 的完整目标包括独立翻译服务、受隔离的编译 worker、受控产物仓库，以及安装/更新和运行时请求入口。独立 CLI 用于先验证同一编译接口和产物格式，随后由服务复用，不作为功能终点。编译 worker 不执行客体初始化函数，不拥有仓库发布权限；运行时取得只读产物句柄。访问控制按应用身份和内容身份处理，不建立任意应用可写的共享执行缓存。

AOT 包与可写 JIT 分片可以采用不同容器，但内部 CompiledUnit 和验证规则应共用。旧 BLA64JC3 缓存通过适配器保留，不能仅修改旧格式常量就宣称新协议完成。

### 运行期 JIT

- 负责未命中 AOT 的入口、运行时生成或解密的代码、动态载入的模块，以及预算之外的区域。
- 保留现有冷解释、baseline 和 hot 分层。静态 ELF 中已经有兼容优化产物的入口直接复用。
- 后台优化编译放在 SourceSnapshot 和发布协议完成以后。第一版可以仍同步编译；把当前函数直接移到线程池会扩大映射与失效竞争。
- 后续按真实 profile 选择优化升级，而不是让“用了 AOT”自动触发另一套优化器。
- 代码改变后先撤销相关入口，重新取得快照和编译请求；不可仅根据旧文件名继续命中。

两条路径在一次进程中可以混用，跨 AOT/JIT 单元的分支首先沿用当前跳转目录。这使未知目标、失效和信号检查保持统一，不要求模块全部成功 AOT 后才能执行。

### 共用安装和发布

```text
validate_bind_install(unit, token):
    校验源依赖、分析窗口、运行库身份、选项、能力和元数据边界
    绑定符号；检查全部重定位目标与写入范围
    AOT：映射不可变产物代码页，构造进程私有绑定数据
    JIT：使用受控代码池写入和指令缓存同步机制
    建立恢复点和入口描述
    在发布同步域内再次检查 token 的映射/失效代际与入口所有权
    若已经过期：不发布，按对应映射/代码池生命周期处理候选
    否则：发布入口，记录已安装产物的依赖和质量级别
```

前台“已持有翻译入口”和后台“尝试安装未翻译/低级入口”使用不同 PublicationToken，但共同遵守同一验证协议。保留现有 fork 锁顺序和信号处理契约。代码池回收是独立后续工作：不能在失效后立即释放仍可能被执行线程、返回缓存或恢复表引用的代码。

## 7 哪些 Rosetta 经验适合移植

Apple 文档确认 Rosetta 的进程内 JIT 与独立持久 AOT 产物、源身份绑定及运行时加载服务。对本项目最有价值的架构经验是明确产物和运行时边界；不能据此推断 Apple 的两条路径在内部使用完全相同的优化器。[Apple Platform Security](https://support.apple.com/guide/security/rosetta-2-on-a-mac-with-apple-silicon-secebb113be1/web)

| 方向 | 本项目已有基础 | 建议及优先级 |
| --- | --- | --- |
| 独立翻译产物及运行时绑定 | CodeReference、恢复重定位、多入口、身份验证 | **最高优先级**，先形成 Compiler/Artifact/Runtime 边界 |
| 跨块 flags 分析 | LBT 条件复用、已审核 flags-preserving spans；NZCV 仍写回 | 后续在统一 CFG/effects 上做 NZCV 四位活跃性；不要复制 x86 PF/AF 规则 |
| 栈操作优化 | 已有 ARM64 STP/LDP、SP 寻址和 memory IR | 先优化重复地址计算和受控 SP 状态流；不是套用 x86 连续 PUSH/POP 模式 |
| 调用返回 | BL/BLR 更新 guest x30，RET/BR 经间接 dispatch；bundle 能收集 continuation | 先保留显式 call/return 语义和入口契约，再试带校验的返回提示 |
| 更大的优化 region | 前向连接、循环和值传递已存在 | 用受控 CFG 和多入口状态分析扩展；bundle 聚合不能当作跨所有入口统一分配 |
| 代码生命周期 | 全局失效代际和代码池 | 先做依赖与生命周期，再讨论跨单元直连和淘汰 |

flags 的初版分析可以采用标准后向数据流：

```text
LiveOut(block) = union(LiveIn(successor))
LiveIn(block)  = UseBeforeDef(block) union (LiveOut(block) - Def(block))

按指令反向：
need_before = reads_flags union (need_after - writes_flags)
```

但“正常后继不用”不等于“可删除状态”。故障、信号、helper、调试和外部入口都可能观察 NZCV。第一阶段可用活跃性选择计算/条件测试路径，同时保留现有提交规则；只有状态恢复可以重建对应 NZCV 时才删除写回。先前 Rosetta 实验观察到死 flags 在受控故障上下文中的差异，因此不能照搬该观察边界。[Rosetta 深入报告](/Users/wuhaichen/Documents/Rosetta2/deep/REPORT.zh-CN.md)

对于调用返回，ARM64 的权威返回目标来自 RET 指定寄存器，常见为 x30，而不是 x86 的弹栈。后续返回提示可以概念化为：

```text
entry = peek_thread_return_hint()
if actual_ret_target == entry.guest_target
   and context_matches(entry)
   and code_generation_is_current(entry):
       jump_to_validated_continuation(entry)
else:
       reset_or_repair_hint()
       normal_indirect_dispatch(actual_ret_target)
```

这还不是直接使用宿主 return 的完整方案。需要覆盖尾调用、RET 非 x30、longjmp、信号、JNI/native callback、代码失效和深递归。先度量现有两级表查找成本，再决定是小型返回提示、间接分支缓存，还是成对宿主调用/返回更合适。[当前调用](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/lite_translator/arm64_to_loongarch64/lite_translate_region.cc:11348)、[当前寄存器分支](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/lite_translator/arm64_to_loongarch64/lite_translate_region.cc:11609)

ARM STP/LDP 当前发射两次访存并各有恢复点。不能简单替换成更宽的 LSX 访存来追求指令数减少；地址边界、部分访存效果、写回时机和内存序需要单独证明。[成对访存](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/lite_translator/arm64_to_loongarch64/lite_translate_region.cc:4539)

## 8 可逐步合并的实施顺序

| 阶段 | 核心改动 | 完成标准 |
| --- | --- | --- |
| 0 基线和契约 | 冻结工作区、记录默认选项、分开编译与执行指标，列出入口/出口及恢复约定 | 能重现当前库和测试；历史文档与当前实现差异明确 |
| 1 编译输入和配置 | 引入 CodeSnapshot、TargetSpec、CompileOptions；统一配置构造与指纹 | 预分析/IR/发射读取同一快照；核心不查询 maps/属性/HWCAP；现有行为和回退保持 |
| 2 产物和加载 | 定义 CompiledUnit、RuntimeAbiManifest、符号引用；分离不可变代码与进程绑定；支持文件映射和 JIT 安装两个后端 | 共用元数据验证和发布；AOT 无需整份复制到代码池；跨 exec/ASLR、共享和失效竞争验证通过 |
| 3 最小离线 AOT | 独立 ELF 驱动、入口规划、产物导出和运行时查找 | 从未执行过的测试 ELF 可提前编译；新进程命中产物，语义通过且所覆盖入口不重新 JIT |
| 4 翻译服务与后台策略 | 受隔离 worker、产物仓库、只读句柄分发、安装/更新触发；快照队列、预算、取消、profile 选择 | 同内容请求去重；进程死亡不破坏产物；过期请求不能发布；fork/zygote 和应用权限隔离正确 |
| 5 优化及跨主机 | 统一 effects/CFG 的 flags、SP、调用返回；进一步剥离宿主头文件和布局 | 每项独立对照、异常与失效验证；x86_64 编译与 LA64 编译产物语义一致 |

阶段 1–2 是维护性改造的主干；阶段 3 才是新离线 AOT 能力的明确完成点。阶段 3 可以先验证 LA64 设备上的独立工具，x86_64 构建机运行的交叉 AOT 随后完成。将“产物与进程解耦”作为第一目标，可以避免一次同时解决所有主机可移植性问题。

**第一批变更建议控制为三个可独立审查的补丁：**

1. 集中 baseline/hot/cache/preinstall 的配置构造，拆出纯 CompileOptions 和 TargetSpec，保持当前指纹字段与失配行为。
2. 所有代码读取转为同一个 CodeSnapshot，保留每条指令的语义 PC；补充源变化和地址偏移验证。
3. 提取“产物入口校验、安装、入口展开”的共用代码，让前台及后台在各自的发布所有权下调用；不在这一批更换锁协议或新增直接分支链接。

这三步为 AOT 建立基础，不能单独标记为“AOT 已实现”。

## 9 验收与失败处理

| 验证项 | 必须证明 |
| --- | --- |
| 编译核心隔离 | 测试输入来自字节缓冲区；不需要初始化 TranslationCache 或客体映射；目标能力由参数给出 |
| 确定性 | 相同 source/target/options 产生相同规范化产物，不随分配地址和 ASLR 改变 |
| 旧路径保持 | baseline、hot、IR 开关、支持前缀及 fallback 语义保持；统计和默认策略不漂移 |
| 真正 AOT | 编译过程不执行客体代码；首次测试进程命中离线产物；缺失入口确实回退到 JIT |
| 重定位 | guest/host ASLR、ADR/ADRP、literal load、BL/BLR、dispatch 和 runtime data 绑定正确 |
| 恢复状态 | 故障恢复、dirty GPR/SIMD、FP 状态、NZCV、页边界、信号与 helper 边界满足现有契约 |
| 版本失配 | 源字节、分析窗口、文件版本、ABI、编译选项或目标特性改变时拒绝产物 |
| 并发与生命周期 | 映射/权限改变、IC IVAU、fork、CLONE_VM、退出、发布竞争不会接受过期代码 |
| 资源 | 编译预算、存储、加载内存、排队和未发布分配可观测、有限制 |
| 性能 | 单独测编译 CPU、验证/重定位/安装延迟、代码大小和执行吞吐；不把“执行 JIT 代码”计作“正在编译” |

现有 persistent cache 用例已覆盖多项跨进程重定位、恢复、权限变化和失效场景，可作为重构回归骨架。[现有用例](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_code_cache_test.cc:844) 新架构仍需要增加纯编译器、产物边界和独立 AOT 验证，不能仅依赖旧测试数量。

构建和设备验证沿用项目流程：先最窄模块，再相关完整测试和产品构建，WSL 构建最多 `-j8`。实施阶段先生成独立候选和测试产物，再决定部署；本次方案不改变设备状态。

结构重构本身不承诺 FPS 提升。AOT 的直接收益主要是减少重复前台编译；持续执行性能主要由产物质量和 dispatch/状态恢复成本决定。用户选择维护性优先，因此第一验收目标是依赖边界清楚、可独立测试、可复用，而不是短期叠加更多优化开关。

## 10 审阅建议

采用“文件映射式 AOT 主路径、独立翻译服务、进程内 JIT 补齐，共用编译核心与恢复/失效协议”的完整目标。保留现有 IR 和 Lite fallback；旧持久缓存作为过渡兼容路径，随后逐步由新产物系统替代。阶段 1–2 建立基础，阶段 3 验证离线能力，阶段 4 完成服务和系统接入。

当前成果是源码依据与迁移方案。所有新类型、模块边界和流程均为建议设计；117 条既有工作区改动保持原样，本次未进行性能测试、提交或部署。

## 11 Rosetta 式完整目标架构

本节明确完整目标，而不是把旧缓存扩容当作终点。Apple 已公开的依据是：独立 AOT 产物、源身份绑定、服务分发只读句柄、映射执行，以及进程内 JIT。[Apple 官方机制](https://support.apple.com/guide/security/rosetta-2-on-a-mac-with-apple-silicon-secebb113be1/web) Rosetta 内部的全部 IR、代码布局、分页策略和配额尚未恢复；下述私有绑定表等细节是本项目建议，不冒充 Apple 已证实的实现。

### 11.1 系统组成

```mermaid
flowchart TD
    P["安装与更新事件 / 空闲调度"] --> S["翻译服务：身份、索引、去重、配额"]
    N["Native Bridge 模块加载"] --> S
    S -->|"没有匹配产物"| W["受隔离的 ARM64→LA64 编译 worker"]
    W --> V["验证与原子发布"]
    V --> R["不可变 AOT 产物仓库"]
    R --> S
    S -->|"返回只读句柄"| M["应用：映射 AOT 代码和只读元数据"]
    M --> B["进程私有绑定表 / 统一入口目录"]
    N -->|"未命中或动态代码"| J["进程内 JIT"]
    J --> B
    B --> X["执行与统一异常恢复、失效"]
```

服务可以以 Android init 服务和受控 IPC 接入，不依赖 macOS 的 oahd、Mach-O 或 Secure Enclave。编译与发布权限分离；服务处理的是确定版本的输入文件及目标 ABI，不接受应用任意指定的输出路径。查询未命中时允许应用继续走现有 JIT，后台生成产物供之后使用。AOT 不要求先运行应用采集 profile；profile 是覆盖与优先级的补充。

### 11.2 产物必须可以直接执行映射

建议使用页对齐的自定义容器或受控 ELF 子集，至少具有：

- 不可变的 LA64 可执行代码段与只读常量段；
- 可映射的 guest-to-host 入口索引和恢复元数据；
- 模块身份、编译选项、目标能力、Runtime ABI 及源依赖；
- 进程绑定表的结构描述，而不是生成进程的绝对指针。

无需把每个单元都交给系统动态链接器；专用加载器可只支持规定的段类型和引用类型。直接映射的执行段不能仍是需要整段解压的旧记录分片。

跨单元的静态本地引用尽量采用相对寻址。helper、模块 load bias、dispatch slot、计数器等进程相关值进入私有绑定数据；代码从已定义的上下文访问绑定。该方案需要审计寄存器压力和额外间接访问，不能预先保证每条热路径更快。现有固定 Li 立即数重定位仍可用于 JIT 和过渡兼容产物，但不作为共享 AOT 代码页的最终形式。

目标是同版本、同目标配置、同内容的产物能够被多个获授权进程映射：干净代码页具备共享条件，各进程仅保留自身绑定和可变状态。无需引入全局共享的 guest CPUState。

### 11.3 三类资源预算分开管理

| 资源 | 新方案 |
| --- | --- |
| 磁盘产物 | 按磁盘空间、应用、版本和使用情况管理；清理旧版本，不把内存预算当作文件容量 |
| AOT 物理驻留页 | 利用内核按需分页与回收；预读只是可控优化，不要求全量常驻 |
| JIT 与私有元数据 | 保留显式预算、编译工作量限制和正确的代码退休协议 |

Linux 已提供按需分页、文件页缓存和内存回收能力，无需为了这一机制复制 Apple 内核。[Linux 内存机制](https://docs.kernel.org/admin-guide/mm/concepts.html)

当前记录池的最大 64 MiB、提前安装默认累计 64 MiB、单模块预安装任务 16 MiB 都属于旧路径。[当前预算代码](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_code_cache.cc:927) 新 AOT 路径不让这些数值决定可用翻译覆盖范围。小型索引缓存仍可有容量限制；物理页被回收也不需要撤销逻辑入口或重新 JIT。映射本身被卸载、源模块变更则仍要走失效和生命周期协议。

### 11.4 完整性校验也应支持按需分页

如果每次启动都读完所有 AOT 字节再校验，虽然最终使用 mmap，仍会产生全量 I/O。建议在生成与发布时建立完整性信息，运行时认证产物身份，并在按需读取时保持校验。

Linux 的 fs-verity 可使文件不可修改，并对读取和 mmap 访问透明验证；文件 digest 能以常数时间取得。可信服务或签名策略仍须认证该 digest，单独启用 fs-verity 不代表产物来源可信。[fs-verity 文档](https://docs.kernel.org/filesystems/fsverity.html)

是否能在当前设备启用，取决于物理宿主内核、底层文件系统及 Waydroid 的挂载方式，本次没有验证。优先考虑受控的受支持底层目录，而不能假定 overlay 路径天然支持。若平台不支持，应选择明确的受控不可变文件与验证后备方案，并记录其加载成本；不能静默跳过校验。

Secure Enclave 的设备密钥和 macOS 补充签名不是文件映射收益的必要条件。Linux 方案应实现自己的来源绑定与访问控制，不宣称拥有相同的硬件信任链。

### 11.5 完整目标的验收

除第 9 节之外，增加以下验收：

1. 生成超过 64 MiB 的有效测试产物，访问分布在整个产物中的入口，不因旧预算而停止覆盖；实际比较 RSS/PSS、缺页、私有脏页和启动 I/O。
2. 多进程加载同一产物，证明代码页具备实际共享效果，进程绑定互不污染；不只比较虚拟地址空间大小。
3. 内存压力下冷页回收后仍能正确继续执行；区分内核缺页与重新编译次数。
4. 入口索引、恢复元数据和完整性验证不强制每次启动预触所有代码页。
5. 服务崩溃、编译中断、产物更新、源变化和运行库升级均有原子发布、拒绝旧产物和 JIT 回退。
6. 服务模式与 CLI 模式对相同规范化输入生成相同产物；动态代码不被错误地纳入稳定共享 AOT。

这些是设计验收条件，尚未在设备上实施或测量。


