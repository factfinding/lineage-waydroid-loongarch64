# ART 的 LoongArch64 原生执行：规划（2026-11-29）

目标：让 Java/Kotlin 代码在 LoongArch64 上原生执行，依次实现快速解释器 nterp、JIT 和 AOT（dex2oat、启动镜像、system_server、应用）。

本文只是规划，还没有动代码。每个阶段开始前再按本文细化，部署照常要用户同意。

## 1. 现状

### 1.1 所有 Java 代码都在最慢的解释器上

ART 有三级执行：
1. 解释器：快的是 nterp（汇编模板），慢的是 switch 解释器（C++）；
2. JIT：在运行时编译热方法；
3. AOT：dex2oat 按 profile 提前编译，再加上启动镜像和 system_server 的预编译。

JIT 和 AOT 共用同一个优化编译器后端。

我们的移植（`art`，项目 `factfinding/android_art`，分支 `loongarch64/lineage-23.2`）只做了运行时部分，后两级和 nterp 都没有。

| 项目 | 状态 | 依据 |
|---|---|---|
| 运行时 `runtime/arch/loongarch64/` | 支持解释器和 JNI；`quick_entrypoints_loongarch64.S` 907 行，riscv64 是 2064 行 | 源码 |
| nterp | 显式关闭：`nterp_disabled_loongarch64.cc` 里是一调用就 abort 的桩 | 源码 |
| 优化编译器后端 | 没有：没有 `code_generator_loongarch64`、汇编器、内建函数、JNI 调用约定 | 源码 |
| JIT | `runtime/jit/jit.cc` 对 LoongArch64 关掉了（"还没有调用约定和宏汇编器"）；`dalvik.vm.usejit=true` 也不起作用 | 源码、设备属性 |
| JNI 桩 | `optimizing_compiler.cc` 让 LoongArch64 一律用通用 JNI 跳板 | 源码 |
| AOT | 产品配置 `WITH_DEXPREOPT := false`（"ART has no compiler backend for LoongArch64 yet"）；`/system/framework` 下没有启动镜像 | `lineage_waydroid_loongarch64.mk`、设备 |
| 应用 dexopt | 状态是 `run-from-apk`（不编译），例如设置是 `arm64: [status=run-from-apk]` | `dumpsys package dexopt` |
| ISA 映射 | `ro.dalvik.vm.isa.arm64=loongarch64` 已设，主 ABI 是 arm64 的应用，dex 代码会按本机 ISA 编译 | 设备属性 |

结果：应用的界面逻辑、framework、system_server（输入分发、窗口管理）、SystemUI、桌面，全部由 switch 解释器逐条执行。真正绘制界面的 HWUI、Skia、Mesa 是原生 LoongArch64 代码，不受影响。`docs/RUNTIME_STATUS.md` 很早就记下过这一点："现有 ART 仍主要以 switch 解释 Java/Dex，缺 LA64 优化 JIT/AOT 与 nterp"。

### 1.2 部署方式

- ART 在设备上是 `/system/apex/com.android.art.apex`（31.7 MB，以 loop 方式挂载到 `/apex/com.android.art`）。
- 和 Berberis 的库、2026-11-23 的 `framework.jar` 一样，可以通过 system overlay（`/var/lib/waydroid/overlay_rw/system/system/apex/`）单独替换这个 APEX，不用换 system/vendor 镜像对。
- 每次部署都要先备份、给出回滚路径，并得到用户同意。

### 1.3 公开参考：android-la64/platform-art

- 位置：`https://github.com/android-la64/platform-art`。开发机上的只读浅克隆在 `~/aosp-la64/reference/android-la64-art`：
  - `a15_larch` 分支，`0621c6a`，2026-03-18；
  - `optimize/All` 分支，`34f8071`。
- 基于 Android 15，许可证 Apache 2.0（文件头保留了 AOSP 的版权声明）。
- 有完整的 LoongArch 后端：
  - 代码生成器 8835 行，127 个指令处理函数（riscv64 是 128 个）；
  - 内建函数 153 个（riscv64 是 164 个）；
  - 汇编器 3857 行，另有测试；
  - nterp 268 个字节码处理（和 riscv64 一样多）；
  - 运行时入口 2011 行。
- 代码是**照 riscv64 逐行翻译**的：注释原样，指令换名，连寄存器类型名都是 `XRegister`。没实现的地方和 riscv64 完全相同。
- 线程寄存器是 `S1`（我们是 `S8`）。
- 文档说 JIT "几乎通过所有测试"、AOT 没做完。半年没有更新，整体只到能进桌面。

**决定：不在它上面改，只作参考。** 原因：
- 版本不对：Android 15 到 16 之间 IR 节点（`nodes.h`）有较大重构，内建函数多了约一千行。
- 约定不同：线程寄存器和运行时入口都和我们的不一样。
- 逐行翻译里的细小语义错误要重新审一遍，成本和自己写差不多。
- 翻译丢掉了 LoongArch 的长处（第 2.2 节）。

用法：核对汇编编码、看某个运行时问题怎么解决时参考它。如果直接借用其中某段代码，要保留原文件头。

## 2. 设计原则

### 2.1 骨架沿用 Android 16 的 riscv64 后端

- ART 后端要实现的接口是固定的：每种 IR 节点的位置约束（`LocationsBuilder`）和代码生成（`InstructionCodeGenerator`）、慢路径、读屏障、栈映射、去优化、JNI 桩、运行时入口、nterp 模板。不管谁写，结构都和 arm64、riscv64 一样。
- 我们用**同一棵树里的 Android 16 riscv64 后端**作结构模板，版本完全对应。LoongArch 和 RISC-V 最接近：都是 32 个通用寄存器，都是 12 位立即数，整数运算都不设条件码，32 位运算的结果都做符号扩展。不同的是 LoongArch 的浮点比较写入单独的条件标志 fcc（第 2.2 节）。
- 在此基础上，每个节点都按 LoongArch 重新选指令，不逐行翻译。

### 2.2 按 LoongArch 设计的地方

下表是实现时要逐条对照手册确认的设计要点：

| 方面 | 做法 |
|---|---|
| 浮点比较 | `fcmp.cond.{s,d}` 写 fcc，直接用 `bceqz/bcnez` 分支；只有需要布尔值时才用 `movcf2gr` |
| 位段、零扩展、掩码 | `bstrpick`、`bstrins` |
| 移位加（数组寻址、`a + (b << n)`） | `alsl.{w,d}`（移位量 1–4） |
| 条件选择（`HSelect`） | `maskeqz` 加 `masknez` 再 `or`，三条，不分支 |
| 访存 | `ldx/stx`（基址加变址）、`ldptr/stptr`（14 位、按 4 字节缩放的偏移），处理大的字段偏移 |
| 常量 | `lu12i.w`、`ori`、`lu32i.d`、`lu52i.d` 按需组合 |
| PC 相对（AOT 的方法、类、字符串引用） | `pcalau12i` 加 12 位偏移，配一个 LoongArch 的 relative patcher（对应 `dex2oat/linker/riscv64/relative_patcher_riscv64`） |
| 原子操作和屏障 | `am*_db.{w,d}`、`ll/sc`；屏障用 `dbar`，细分提示要在 3A6000 上实测后再用 |
| 分支范围 | `beq` 等 ±128 KiB，`beqz/bnez` ±4 MiB，`b/bl` ±128 MiB；超出范围要做中转（veneer）或长跳 |
| 内建函数 | 都有现成指令：CRC32（`crc.w.*.w`）、`Integer.reverse/reverseBytes`（`bitrev`/`revb`）、`numberOfLeading/TrailingZeros`（`clz/ctz`）、`Math.abs/min/max` |
| Java 浮点语义 | `fmax/fmin` 遇到 NaN 的行为和 Java 的 `Math.max/min` 不同，要处理；浮点转整数的 NaN 和饱和行为要逐个核对 |
| 向量化 | 3A6000 有 LSX（128 位）和 LASX（256 位）；ART 的向量化器先接 LSX，LASX 作为后续选项 |
| 非对齐访问 | LA64 支持（UAL），字符串比较等内建函数可以按 8 字节读 |

### 2.3 保持我们现有的约定

- ART 的线程寄存器 TR 保持 **`$s8`（r31）**。我们的运行时、JNI 入口和 Berberis 的约定都基于它。
- `r21` 和 `$tp` 永不分配。
- 其余的寄存器分工（临时寄存器、被调用者保存寄存器）在阶段 A 定下来，写进 `registers_loongarch64.h` 和本文。
- 托管调用约定：参数 `a0`–`a7`（`a0` 是 `ArtMethod*`）、`fa0`–`fa7`，返回值 `a0`/`fa0`。被调用者保存的是 `s0`–`s7` 和 `fs0`–`fs7`；`s8` 是 TR。阶段 A 对照 riscv64 定稿。
- Berberis 不受影响：它和 ART 之间只通过 JNI 和 C ABI 交互，`$s8` 本来就是被调用者保存寄存器。要特别验证信号处理：ART 用 SIGSEGV 实现隐式空检查和栈溢出检查，Berberis 也处理 guest 故障，两者都走 sigchain。

### 2.4 开关、回滚、验证

- 每个阶段一个开关，默认关闭，作为属性读取，名字在实现时定。关闭时行为和现在完全一样。
- ART 的改动打包进 `com.android.art.apex`，经 system overlay 部署，备份和回滚方式和库部署相同。
- 正确性先过 ART 自带的测试（第 4 节），再看应用；性能对比要说明测的是哪个版本。

## 3. 阶段

### 阶段 T：测试设施（先做，贯穿全程）

- **run-test**：`art/test/testrunner/testrunner.py` 有虚拟机模式（`ART_TEST_ON_VM`），`env.py` 里的 `ART_SSH_CMD`、`ART_SCP_CMD` 可以换成自己的命令。
  - 写一个包装：经 la64-root 加 `lxc-attach` 进 Waydroid 容器执行，文件放进容器的 `/data` 下。
  - 测试依赖要用 -j8 编译。
- **gtest**：ART 的 gtest（运行时、编译器、dex2oat 等）按 `art/test/Android.bp` 里的 `android_loongarch64` 目标编出来，推到容器里运行，方式和 Berberis 的设备测试一样。
- **基线**：先在现在的 switch 解释器下跑一遍 run-test，得到"本来就失败"的清单。之后每个阶段都和这份基线比较。
- **性能基准**：
  - 一组 Java 微基准：循环、字段访问、虚调用、接口调用、字符串、集合、异常，用容器里的 `dalvikvm` 直接跑；
  - 应用级：`am start -W` 的冷/热启动时间，脚本化滑动时 `dumpsys gfxinfo` 的掉帧率。

### 阶段 A：汇编器和运行时基础（约 1–2 周）

- **汇编器**：`compiler/utils/loongarch64/`，对应 riscv64 的 `assembler`、`jni_macro_assembler`、`managed_register` 及其测试。
  - 编码测试用 ART 的 `assembler_test` 框架，参照用 LLVM 21（`toolchain-workspace`）或设备上 GNU as 的输出。
  - 这和 Berberis 验证 `FldS` 编码的方式一样。
- **反汇编器**：`disassembler/disassembler_loongarch64`，给 `oatdump` 和调试用。
- **运行时**（以 riscv64 为模板扩展 `runtime/arch/loongarch64/`）：
  - 托管 ABI 的调用入口：`art_quick_invoke_stub`、解析跳板、IMT 冲突、异常投递、类初始化、分配等；
  - 并发复制 GC 的读屏障标记入口；
  - `context`（长跳转）、`callee_save_frame`、栈回溯；
  - `fault_handler` 处理隐式空检查和栈溢出检查。
- **验收**：汇编器测试全过；运行时 gtest 全过；关着开关时，设备上行为和现在一样。

### 阶段 B：nterp（约 1–2 周）

- 按 Android 16 的 `runtime/interpreter/mterp/riscv64/*.S` 写 `runtime/interpreter/mterp/loongarch64/`，并在 `runtime/Android.bp` 里加 `libart_mterp.loongarch64` 的生成规则。
- `nterp.cc` 对 LoongArch64 打开 `IsNterpSupported()`（受开关控制），删掉 `nterp_disabled_loongarch64.cc`。
- 模板里用上第 2.2 节的指令（`alsl`、`bstrpick`、fcc 分支等）。
- **验收**：
  - run-test 在 nterp 下不比基线差；
  - 微基准相对 switch 解释器的提升（其他架构的经验是 2–3 倍）；
  - 应用启动和滑动的对比。
- 这一步做完，所有 Java 代码就离开了 switch 解释器，可以单独部署。

### 阶段 C：优化编译器后端和 JIT（数周）

- `compiler/optimizing/`：`code_generator_loongarch64`、`intrinsics_loongarch64`、`instruction_simplifier_loongarch64`、`critical_native_abi_fixup_loongarch64`，在 `code_generator.cc` 里登记。
- `compiler/jni/quick/loongarch64/`：调用约定，用于编译后的 JNI 桩；`optimizing_compiler.cc` 不再强制走通用 JNI 跳板。
- `jit.cc` 去掉对 LoongArch64 的关闭（受开关控制）。
- 顺序：先做整数、对象、调用、异常、类型检查、读屏障；然后是浮点和内建函数；最后是向量化（LSX）。
- **验收**：
  - 代码生成器和优化器的 gtest（`codegen_test` 等）全过；
  - run-test 在 JIT 下（含 `--jit` 和强制编译的变体）不比基线差；
  - 微基准和应用对比。

### 阶段 D：AOT（数周）

- dex2oat 支持 `--instruction-set=loongarch64`。
- `dex2oat/linker/loongarch64/relative_patcher_loongarch64`：处理 `pcalau12i` 加偏移的重定位。
- 启动镜像和 system_server：
  - 优先由设备上的 odrefresh 生成（放在 `/data/misc/apexdata/com.android.art`，不用改 system 镜像）；
  - 或者打开 `WITH_DEXPREOPT`，在构建时生成，但这要换 system/vendor 镜像对，需要用户另行授权。
  - 我们的 `odrefresh/odr_config.h` 已经认识 `kLoongArch64`，odsign 测试也做过适配（`e319b10`）。
- 应用 dexopt：验证在 `ro.dalvik.vm.isa.arm64=loongarch64` 下，主 ABI 是 arm64 的应用和纯 Java 应用都按 `speed-profile` 生成 LoongArch64 代码，而不是 `run-from-apk`。
- **验收**：run-test 的 AOT 变体不比基线差；开机时间、应用冷启动、dexopt 耗时和存储占用都有记录。

### 阶段 E：持续优化

- 补齐其余内建函数，向量化接 LASX，代码生成器的 LoongArch 专项优化。
- 按应用的 profile 找热点。

## 4. 验证

| 层次 | 内容 | 用在 |
|---|---|---|
| 编码 | 汇编器测试，和 LLVM/GNU as 的输出逐条对比 | A |
| 单元 | ART gtest：运行时、编译器、dex2oat、relative patcher | A–D |
| 语义 | run-test，分解释器、nterp、JIT、AOT 各变体，对比基线 | B–D |
| 集成 | 开机、system_server、SystemUI、设置、桌面、Play 商店、WebView 应用、含 Berberis 的 ARM64 应用 | B–D |
| 性能 | Java 微基准、`am start -W`、`dumpsys gfxinfo` 掉帧率 | B–E |

性能报告要分开写：CPU 微基准、启动时间、帧率，并注明测的是哪个版本。

## 5. 风险

- **GC 和读屏障**：并发复制 GC 要求编译后的代码在每次引用加载时都正确处理读屏障。出错的表现是随机崩溃和对象损坏，要靠 run-test 里的 GC 压力测试暴露。
- **栈映射和去优化**：栈映射错了，GC 会漏扫引用，去优化会出错。
- **信号**：隐式空检查和栈溢出用 SIGSEGV，Berberis 也处理信号；两者都走 sigchain，要专门测试 ARM64 应用和 Java 代码交替执行的情形。
- **JIT 代码缓存**：可写可执行内存的布局和 W^X 策略、指令缓存刷新（LoongArch 用 `ibar`）。
- **APEX 签名**：替换的 APEX 要用和原来相同的密钥签名；构建生成的 APEX 用的是同一套测试密钥，部署前在设备上确认 apexd 接受。
- **工作量**：总体按月计。B 阶段完成后就能单独上线，不必等全部做完。

## 6. 文件对照（我们的树，Android 16）

| 要新增或扩展的 LoongArch64 文件 | riscv64 模板 |
|---|---|
| `compiler/utils/loongarch64/*` | `compiler/utils/riscv64/*` |
| `compiler/jni/quick/loongarch64/calling_convention_loongarch64.*` | `compiler/jni/quick/riscv64/*` |
| `compiler/optimizing/*_loongarch64.*` | `compiler/optimizing/*_riscv64.*`（含 `nodes_riscv64.h`） |
| `dex2oat/linker/loongarch64/relative_patcher_loongarch64.*` | `dex2oat/linker/riscv64/relative_patcher_riscv64.*` |
| `disassembler/disassembler_loongarch64.*` | `disassembler/disassembler_riscv64.*` |
| `runtime/arch/loongarch64/*`（扩展） | `runtime/arch/riscv64/*` |
| `runtime/interpreter/mterp/loongarch64/*.S` | `runtime/interpreter/mterp/riscv64/*.S` |

还要改的地方：
- `compiler/Android.bp`、`runtime/Android.bp`；
- `compiler/optimizing/code_generator.cc`（登记新后端）、`optimizing_compiler.cc`（JNI）；
- `runtime/jit/jit.cc`、`runtime/interpreter/mterp/nterp.cc`；
- 产品配置 `WITH_DEXPREOPT`（阶段 D）。
