# 平局远离零舍入的原生实现（berberis.native_ties_away，2026-11-29）

新开关 `berberis.native_ties_away`，默认关闭，进 codegen key。
- FRINTA 还需要 `native_fp_round`。
- 实现：Berberis `f8c2fe25`。
- 候选库 `1482a718`，测试程序 `12bc2628`。
- 来由：`../libm-20261129/` 的发现 1。ARM optimized-routines 的 `exp` 有 61% 的时间花在 FRINTA 和 FCVTAS 的精确路径上。

## 背景

FRINTA、FCVTAS、FCVTAU 都是"就近舍入，平局远离零"，LoongArch 没有这种舍入模式，所以原来一律走精确叶函数：
- 保存 FCSR，把向量寄存器存到栈上，调用软件实现，再恢复。
- 区域里只要有一条，懒 FPSR 就整体失效（`AllFloatNative`）。

用到这三条指令的有：
- `exp`、`pow`（frinta、fcvtas），`sinf`、`cosf`、`expf`、`powf`；
- `round`、`lround`；
- 编译器内联的 `roundf`、`lroundf`。

## 做法（`TiesAwayBias`）

- 在就近舍入（平局取偶）模式下算 `x + copysign(c, x)`。c 是小于 0.5 的最大值：双精度 `0x3fdfffffffffffff`，单精度 `0x3effffff`。
- FRINTA 再用 `vfrintrz` 截断；FCVTAS、FCVTAU 用现有的 `ftintrz` 截断转换。
- 为什么正确：
  - 平局 k + 0.5 加上 c 等于 k + 1 − (0.5 − c)，舍入后正好是 k + 1。在 1 的下方这个值恰好位于两个相邻浮点数正中间，取偶得到 1；更大的 k 离 k + 1 更近。
  - 比平局小的值，和仍小于 k + 1，截断后是 k。
  - 整数、没有小数部分的大数、无穷大、零（连同符号）都不变。
  - NaN 被安静化，sNaN 置 IOC，和 ARM 一样。
- **前提一：guest 的 IXC 已经置位。** 加法会在 ARM 不置 IXC 的地方置 IXC，所以和其他 FRINT 一样，只有 IXC 已经置位（在 FPSR 里，或者挂在主机 Flags 里）时才走原生路径。IXC 是粘滞位，再置一次也不会改变它（`BranchUnlessInexactKnown`，从 `NativeRound` 里提出来的）。
- **前提二：FPCR.RMode 是 RN**（`BranchUnlessRoundToNearest`）。
- 两个前提有一个不满足，就走精确路径。
- **非懒 FPSR 时 FRINTA 要合并 Cause**：FCSR 的 Cause 字段只记录最近一条指令的异常，而 sNaN 的 IOC 出在加法上，所以 FRINTA 把加法和截断两次的 Cause 合并。FCVTAS 和 FCVTAU 的转换本身会对 NaN 置 IOC，不需要合并。

## 结果（`r1/`）

**正确性**
- `NativeFpTest` 38 项全过（`r0/`）：
  - `ConvertRoundMatchesExactPath` 和它的生产配置版本新增了这些形式：FRINTA（S、D、4S、2D、2S），FCVTAS 和 FCVTAU（从 S/D 转到 W/X、向量、标量 SIMD）。
  - 它们和精确路径逐位一致，FPSR 也一致；覆盖所有舍入模式、FZ 和 DN，以及 IXC 置位和清零两种初值。
  - 开开关后这些形式的主体都比精确路径的一条跳转大（`NATIVE_TIES_AWAY` 行：主体 108–208 字节，对 20–24 字节），确认走的是原生路径。
- 完整设备套件 4505 项：
  - 默认、生产开关两种模式下全过。
  - 生产开关加 `pc_relative_addresses` 和本开关的模式下：
    - r1 只有 `CallInliningTest.CallerFollowsRewrittenCallee` 失败。它是已知会偶发失败的测试，单独运行时无论开不开开关都会中止（`table_of_tables.h:41`，`ci.sh`）。
    - r2 复测全过。
- libmcmp（`BERBERIS_HOST_LIBM=0`，即 guest libm 在翻译下运行，开本开关）：46 个函数（新加了 `round` 和 `roundf`）全部和主机 libm 逐位一致。

**性能**（perf stat，JIT 热区域，3 轮中位数）

| 用例 | 关 | 开 | 比 |
|---|---:|---:|---:|
| insnmix libm（guest libm：sin 加 exp） | 321.4 周期/次（1103.5 条） | 184.5 周期/次（866.6 条） | **0.574** |
| insnmix fp_convert（不含这三条指令） | 8.367G 周期 | 8.438G 周期 | 1.008 |

- 生产配置下这些 libm 函数大多已经转给主机 libm（`berberis.host_libm`），所以本开关的收益主要在应用自己的代码里：内联的 `roundf`/`lroundf`，以及静态链接或自带的数学函数。

## 文件

- `tiesaway-round.sh`：一轮测试。依次是 `NativeFpTest`、三种模式的完整套件、libmcmp、perf stat。
- `ci.sh`：`CallInliningTest` 在四种环境下各单独运行 3 次。
- `r0/`：定向测试；`r1/`：完整一轮；`r2/`：新开关模式的套件复测。
