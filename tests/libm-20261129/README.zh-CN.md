# insnmix libm 为什么比原生慢 10 倍（2026-11-29）

insnmix 的 libm 用例每次迭代计算一次 `sin(x) + exp(-x)`，x 在 0.1 到 3 之间循环。
数据来自 `../leafcall-20261128/libcost/perf-stat.txt`，取 3 倍规模减 1 倍规模，只剩内核部分：

| | 每次迭代周期 | 指令 | IPC |
|---|---:|---:|---:|
| 原生 loongarch64 | 32.1 | 143 | 4.46 |
| 翻译（库 `d045221e`，开关关） | 327.8 | 1127 | 3.44 |

慢 10.2 倍，指令多 7.9 倍。IPC 并不低，问题在于翻译后的指令太多。

## 数据来源

- **剖析数据**：`logs/libcost-20261128/libm`（`../leafcall-20261128/libcost/prof.sh`），在库 `775af043` 和当时的设备属性下采得，共 1959 个样本。
  - 82% 的样本落在 guest libm 的系统 AOT 单元里。
  - `berberis.leaf_host_calls` 不改变生成的代码，所以这些代码和现在部署的 `d045221e` 相同。
- **主机代码**：`unitdump.py` 从剖析数据里取出带样本的 AOT 单元和 JIT 区域，逐条反汇编，标出每条指令的样本数和 `p14-overhead.py` 给的分类。摘录在 `hot-excerpts.txt`。
- **guest 代码**：`guest-libm.txt` 是 guest `libm.so` 里 `sin`、`exp`、`__kernel_sin`、`__kernel_cos` 的反汇编。

| 单元 | 样本 | 主机代码 |
|---|---:|---|
| `exp`（0x182e8，guest 220 字节） | 35.5% | 12,412 字节 |
| `sin`（0x29824，952 字节） | 35.0% | 32,964 字节 |
| insnmix 的循环（JIT 区域） | 12.4% | |
| `__kernel_cos` | 5.4% | |
| `__kernel_sin` | 4.3% | |
| `powf`（insnmix 自己的调用） | 1.7% | |

guest 端的热路径并不长：
- `exp` 是 33 条直线代码，没有调用。
- `__kernel_cos` 是 38 条。
- `sin` 包括栈保护、阈值比较、rem_pio2 的中等路径，最后尾调用内核函数。

guest 和原生每次迭代的指令数大致相当，都是一百多条。

## 发现

### 1. `exp` 里 61% 的时间花在 FRINTA 和 FCVTAS 的精确路径上

`exp` 是 ARM optimized-routines 的实现。aarch64 上 `TOINT_INTRINSICS=1`，所以用到 `frinta d3, d1` 和 `fcvtas x9, d1`，也就是就近舍入、平局远离零。

LoongArch 没有这种舍入模式：
- `NativeRoundShape` 排除了 rounding 4，注释是 "FRINTA has no LoongArch mode and stays exact"。
- `NativeConvertShape` 也只接受 N/P/M/Z。

所以这两条指令都走精确叶函数：保存 FCSR，把几个向量寄存器存到栈上，调用一段上百条指令的软件实现，再恢复。

`exp` 单元的 696 个样本里：
- 主路径 270 个；
- 两处叶函数调用的桩 75 个；
- 精确实现本身 351 个。

叶函数部分合计 426 个，占整个用例的 21.7%。

还有连带的代价：
- `lazy_fpsr_` 要求 `AllFloatNative(r, p)`，即单元里每个 FP 节点都能原生执行（`unified_native.cc:704`）。
- `exp` 里有这两条，懒 FPSR 就整体失效。
- 结果每条 FP 运算后面都多 4 条：`movfcsr2gr`、`bitrev.w`、`bstrpick.d 7,3`、`or`，把标志累加进 FPSR（`NativeFloatResult` 的非懒分支）。
- `__kernel_cos` 没有这两条指令，就没有这 4 条。

guest libm 里用到 FRINTA、FCVTAS、FCVTAU 的函数有：`sinf`、`cosf`、`sincosf`、`expf`、`powf`、`exp`、`pow`，以及 `round`、`lround`、`llround` 和它们的 f 版本。前几个是游戏里最常用的单精度数学函数，都同时付出这两种代价。

### 2. 每个标量 FP 结果多 2 条，还拉长了依赖链

标量结果先算进 `$vr3`，再经 `WriteLowVector` 写入目标：先 `vxor.v dst` 清零，再 `vextrins.d dst, $vr3`。

这是因为 IR 里每个 FP 值都是 128 位的 V 寄存器，ARM 写 Dn 时会把高 64 位清零；LoongArch 的标量 FP 指令执行后，高位是未定义的。

浮点 load 也一样，`fld.d` 之后要 `vinsgr2vr.d dst, $zero, 1`。

`__kernel_cos` 从入口到最后一条有样本的指令，一共 198 条：

| 类别 | 条数 |
|---|---:|
| guest 的 FP 运算本身 | 23 |
| 清高位 | 46 |
| FPCR 检查 | 23 |

多项式求值是一条连续的依赖链，每一步的 `vextrins` 都在关键路径上。

### 3. 每个 `adrp` + `ldr` 常量加载变成 10 条

`__kernel_cos` 用 `adrp x8, page; ldr d3, [x8, #off]` 取多项式系数，一共 7 次。翻译后：

- **adrp**：`addi.d $a3, $s7, k; srli.d 12; slli.d 12; lu12i.w; add.d`，在运行时从 guest pc 重新算页地址，每次 5 条。同一页的 adrp 也不合并。
- **ldr**：`ori; add.d` 加偏移，然后 sanitize（`bstrpick.d 55,0`），然后 `fld.d`，再加上清高位的 `vinsgr2vr.d`，共 5 条。

可以省掉的部分：
- 库的装载偏移按页对齐，所以 `pc & 0xfff` 在编译时就已知。页地址等于 `$s7` 加一个常量，同一单元里的多次 adrp 可以共用一个基址。
- 由 guest pc 算出的地址不可能带标签，不需要 sanitize。

### 4. 整数常量和零扩展（`sin`）

msun 的 `sin` 用 `mov w8, #0x21fb; movk w8, #0x3fe9, lsl #16` 这种写法构造阈值，和 `GET_HIGH_WORD` 的结果比较。

- **常量**：每个 MOVK 生成 `LiOptimized(mask); and; LiOptimized(imm); or`，一对 MOVZ+MOVK 共 9 条主机指令。值其实是编译时常量，2 条就够。
  - `region_optimizer.cc` 的 known-bits 分析会折叠 `kInsert16`。
  - 但 `berberis.region_optimization` 是关闭的：2026-11-09 在小 JIT 区域上测过，有回退（`docs/BERBERIS_SECOND_TIER_PLAN_20261118.zh-CN.md` 1.6 节）。
  - 之后没有在函数级 AOT 单元上重新测过。
- **零扩展**：32 位比较之前，两个输入都要再做一次 `bstrpick.d 31,0`，即使它们刚做过零扩展，甚至输入是常量。
- **样本**：`sin` 的 685 个样本里，const 93、zext32 87、sanitize 91、state 118。

### 5. 其他

- **栈访问**：guest 以 SP 为基址的访问，每次都是 `addi.d` + sanitize + 访问。
- **单元出入口**：要从 ThreadState 读取或写回用到的 guest 寄存器，`sin` 有 10 多条 `ld.d`。每次跨单元的调用和返回都要付一遍。这属于结构性问题。
- **FPCR 检查**：每条 FP 运算前都有一条 `bnez $s6`，不在依赖链上，代价较小。

## 主机 libm 和 guest libm 的结果逐位相同（`libmcmp.c`）

另一条路是把 guest 的 libm 调用转发给主机 libm，前提是结果一样。

- **两边源码相同**：bionic 的 loongarch64 和 arm64 libm 用同一套源码（msun 和 ARM optimized-routines），只有 fenv 和 ceil/floor 等几个函数不同。
- **差异只可能来自编译**：比如乘加是否合并成 FMA。这需要实测。
- **上游的现状**：native_bridge_support 已经有 libm 代理，guest libm 里的 `expf`、`powf` 是 4 字节的桩，转发给主机。走的是 C++ 原路径。

实验做法：
- `libmcmp.c` 分别编译成 aarch64 和 loongarch64 两个版本。
- guest 版本由 `berberis_program_runner_arm64` 按设备属性翻译运行（库 `d045221e`），把每个输入的位和结果的位写到管道里。
- 原生版本读这个流，先核对输入相同，再用主机 libm 计算并逐位比较。结果都是 NaN 时算相同，不比较 payload。
- guest 的 `expf`、`powf` 本来就转给主机，所以 aarch64 版本改调 guest 的实现 `__expf_finite`、`__powf_finite`。
- 两边用 `-ffp-contract=off` 编译，输入只用整数运算和精确转换生成，所以两边算出的输入相同；比较程序也会逐条核对。
- 先做了一次反向检查：把 `sinf` 的结果流喂给 `cosf` 的比较，差异和输入不同都能检出。

输入覆盖：

| 函数 | 输入 |
|---|---|
| 一元双精度 | 约 446 万个：随机位模式（含 NaN、无穷、次正规数）、[-1,1]、[-32,32]、2^±64 的对数均匀分布、2^64 到 2^1023 的大数（三角函数走 `__kernel_rem_pio2`），以及 40 个特殊值 |
| 一元单精度 | 约 1992 万个：1677 万个分散在全部 2^32 个位模式上，加 [-1,1]、[-32,32]、[-1024,1024] |
| 二元函数 | 367 万对（双精度）和 472 万对（单精度）：随机位、常用区间、整数指数，以及特殊值的两两组合 |

结果（`libmcmp-device.txt`）：44 个函数**全部逐位相同**，没有一个结果不同，也没有符号零或 NaN 的差异。

函数列表：
- 双精度：sin、cos、tan、asin、acos、atan、sinh、cosh、tanh、exp、exp2、expm1、log、log2、log10、log1p、cbrt、atan2、pow、hypot、fmod、sincos。
- 单精度：上面每个函数对应的 f 版本。

两边的 libm 都不设置 errno：exp(1000)、log(-1)、log(0)、pow(-1, 0.5)、expf(1000) 之后 errno 都是 0。所以转发不用处理 errno。

结论：把这些函数转发给主机 libm，结果和现在翻译 guest libm 完全一致，不需要放宽任何语义。

## 建议的顺序

每项单独一个开关，默认关闭，用 kernels 和 insnmix 衡量。

0. **把上面 44 个函数转发给主机 libm**（`expf`、`powf` 一并改走快入口）。已实现为 `berberis.host_libm`（Berberis `4f5b5e4c`），insnmix libm 每次迭代从 322 周期降到 98，见 `../hostlibm-20261129/`。
   - 入口沿用 `berberis.leaf_host_calls` 的做法，扩展到浮点参数：从 guest v0/v1 取参数放进 `$fa0`/`$fa1`，调用主机函数，把结果写回 v0 并清零高位；指针参数（sincos）走 x0/x1。
   - 不切换 FCSR：guest 的舍入模式已经在 FCSR 里，主机函数产生的异常标志按待结算标志处理，和 ARM 上 guest libm 的行为一样。
   - 登记方式：guest libm 的构造函数拦截 `expf` 时会装载 `libberberis_proxy_libm.so`（`proxy_loader.cc` 的 `InterceptGuestSymbol`）。这时按 guest libm 的符号表查出这些函数的地址，同样登记成主机调用。这样不用重新编译 guest libm，开关关闭时仍然运行原来的 guest 代码，也可以按应用关闭。
   - 预计 insnmix libm 每次迭代从 328 周期降到 60 左右（原生 32）。
1. **原生 FRINTA、FCVTAS、FCVTAU**（发现 1）。应用自己的代码里也有这些指令，例如编译器内联的 `roundf`、`lroundf`。已实现为 `berberis.native_ties_away`（Berberis `f8c2fe25`），guest libm 下 insnmix libm 0.574，见 `../tiesaway-20261129/`。
   - 做法：在 RN 模式下算 `x + copysign(0.49999999999999994, x)`，再截断。FRINTA 用 `vfrintrz`，FCVTAS/FCVTAU 用现有的 FCVTZS/FCVTZU 原生路径。单精度用 `0x3effffff`。
   - 正确性：对所有有限值都等于平局远离零。用的是刚好比 0.5 小一点的常数，不是 0.5 本身，所以 0.49999999999999994 这类经典反例不会出错。大于 2^52 的数、无穷大和 NaN 都原样通过。
   - FPCR 不是 RN 时走精确路径。
   - 这个序列会额外报 inexact，所以沿用 `NativeRound` 的规则：只在 guest 的 IXC 已经置位时走原生路径，包括懒或延迟标志里待结算的 I。
   - 预计效果：省掉本用例 21.7% 的时间，`exp` 也能用回懒 FPSR。
2. **标量 FP 结果的高位按需清零**（发现 2）。已实现为 `berberis.lazy_fp_upper`（Berberis `8acb05d2`），kernels 几何平均快 0.2–1.6%，2026-11-29 14:47 已部署（库 `d61a5be7`），见 `../lazyupper-20261129/` 和 `../deploy-20261129c/`。
   - 每个值记录"高位未清零"。标量 FP 运算直接写目标寄存器。
   - 只在需要整个 128 位的地方清零：向量运算、128 位存储、写回 ThreadState、块参数。
   - 预计效果：每条标量运算少 2 条，依赖链每步少一次 `vextrins`。
3. **PC 相对常量加载**（发现 3）。已实现为 `berberis.pc_relative_addresses`（Berberis `815b4a2a`），kernels 基本持平，insnmix libc_memcpy 0.953，AOT 产物小 0.43%，见 `../pcrel-20261129/`。
   - adrp 算成 `$s7` 加常量，单元内共用基址，加载时不做 sanitize，偏移直接放进 `fld.d`。
   - 要先确认 AOT 装载时偏移总是按页对齐。
4. **在函数级 AOT 单元上重新测 region_optimization**（发现 4），并检查零扩展消除能否用上 known-bits。
5. SP 相对访问的 sanitize 和 FPCR 检查外提，收益较小，放在后面。

## 文件

- `unitdump.py`：带样本的单元，逐条反汇编并分类。在开发机的 `~/aosp-la64` 下运行：`python3 unitdump.py CAPTURE STORE insnmix [MIN]`。
- `hot-excerpts.txt`：`exp`、`sin`、`__kernel_cos` 热路径的主机代码摘录，以及各单元的分类汇总。
- `guest-libm.txt`：guest 代码。
- `libmcmp.c`、`libmcmp-round.sh`：主机和 guest 的 libm 结果对比。在开发机的 `~/aosp-la64` 下运行，设备要空闲；`FUNCS` 选函数，`GUEST_ENV` 给 guest 加环境变量，`NAME` 指定输出名。
- `libmcmp-device.txt`：对比结果，含两边 `libm.so` 和翻译库的哈希。
