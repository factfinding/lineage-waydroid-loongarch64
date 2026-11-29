# 让更多标量 FP 值保留脏高位（unread_destination、known_zero_upper，2026-11-29）

两个新开关，都默认关闭，进 codegen key，都需要 `lazy_fp_upper`：
- `berberis.unread_destination`
- `berberis.known_zero_upper`

实现：Berberis `7e0908cf`，候选库 `3ee28b6e`，测试程序 `d37f4233`。来由：`../lazyupper-20261129/` 的"后续"，从入口或常量开始的循环累加值仍然每次清零。

## 查出来的问题

`lazy_fp_upper` 在读者检查里把节点的所有输入都当作读者：
- 每个 FP 节点的第 2 个输入都是**目标寄存器的旧值**（`region_ir.cc` 里 `.ra = fp.rd`）；一元运算的第 1 个输入是第二操作数寄存器。
- `NativeFloat` 从不读这些输入，但分析把它们算成读整个 128 位的读者。
- 结果是：只要一条 FP 运算覆盖写某个寄存器，寄存器里原来那个值就要在产生时清零。循环累加值每次迭代都被覆盖写，所以从来没有保留过脏高位，Reductions 也就一直没变快。

## 做法

**`unread_destination`**
- 节点不读的输入不再算读者。
- `FloatSlow` 和特殊 FPCR 回退本来就会先清零所有脏输入，所以是安全的。

**`known_zero_upper`**
- 块参数的入边如果是"已知在参数有效位以上为零"的值，也算兼容（`ZeroAbove`）。这类值包括：
  - 保持完整的标量结果、S/D 加载：零位置是它们的宽度；
  - 64 位的 MOVI/FMOV splat：64，常量小于 2^32 时是 32；
  - 零 splat：0；
  - 只接收这类值的参数：用从下往上的不动点求出。
- 这样，从 `movi d0, #0` 或 `fmov s0, wzr` 开始的累加循环也不再清零。
- 出口和恢复时的清零对这类值没有影响（高位本来就是 0）。

**`lazy_fp_upper` 自身的错误（修复，不加开关）**
- 原来块参数的有效位数取各条脏入边的**最小值**。
- 如果一条入边是 S 结果、另一条是 D 结果，汇合后又只按 S 读，出口就会把 D 结果第 32–63 位的有效数据清掉。
- 现在要求各条脏入边的位数一致，不一致时参数保持完整。实际代码里很难出现。

## 结果

**正确性**
- 定向测试 25 项，两种环境下都全过（`t3/`）。
- 新测试 `NativeFpTest.KnownZeroUpperSequencesMatchExactPath`：
  - 10 段序列，在 lazy 单开、加 unread、两个都开三种配置下和精确路径对比（向量、通用寄存器、内存、FPSR），并检查主体大小。
  - 序列覆盖：覆盖写同一寄存器的链；从标量结果、MOVI、FMOV WZR、FMOV #1.0、128 位 MOVI 开始的循环；起始值直接到达出口；起始值第 32–63 位非零；2D 读者；S/D 汇合。
- 完整设备套件 4506 项：默认、生产开关、生产开关加两个新开关，三种模式都全过（`r2/`）。

**kernels 几何平均**（`r2/`，各 3 轮；JIT 相对 fj-prod，AOT 相对 fa-prod）

| 测试组 | unread（JIT / AOT） | 两个都开（JIT / AOT） |
|---|---:|---:|
| contract | 0.980 / 0.980 | 0.972 / 0.971 |
| vector | 0.944 / 0.957 | 0.943 / 0.951 |
| scalar | 0.966 / 0.965 | 0.958 / 0.957 |

变快最多的用例（两个都开）：

| 用例 | 比 |
|---|---:|
| sor | 0.86–0.93 |
| IndirectAddressing-flt | 0.86–0.90 |
| sparse | 0.90–0.93 |
| fft | 0.91–0.94 |
| ControlLoops | 0.92–0.98 |
| Reductions-flt（AOT） | 0.92–0.93 |

insnmix：0.992（fp_add_mul 0.95，fp_div_sqrt 0.96，fp_convert 0.90）。

**回退和原因**
- scalar 组：
  - lu 的 JIT 是 1.07，AOT 是 0.98–0.99；
  - ControlLoops-dbl 的 JIT 在 unread 单开时是 1.04，两个都开时是 1.01。
- 原因是**伪依赖**：标量 FP 指令把结果直接写进目标寄存器时，要等这个寄存器的旧值。原来先写临时寄存器，再用 `vxor`（清零惯用法）加 `vextrins` 插入，不依赖目标的旧值。
- 对照实验（`exp/`）：在目标寄存器不是输入时，先 `vxor d,d,d` 再直接写，对比只开 unread：

  | 构建 | 先 vxor 的结果 |
  |---|---|
  | scalar | lu 0.87，ControlLoops-dbl 0.93 |
  | vector | 几何平均 1.01（sparse、IndirectAddressing-flt 变慢） |

  一律打断依赖不划算，没有采用。实验代码没有提交。

## 文件

- `zeroupper-round.sh`：一轮测试。依次是定向测试（两种环境）、三种模式的完整套件，以及 kernels 和 insnmix 的三种配置（prod、unread、zero）。
- `t3/`：定向测试。
- `r2/`：完整一轮。r1 因为沿用了上一次失败时追加的 `targeted.txt` 而停止，脚本已改成每轮先清空。
- `exp/`：打断依赖的对照实验。

## 后续

- 部署时持久化 `berberis.unread_destination=1` 和 `berberis.known_zero_upper=1`。部署与否由用户决定。
- 只在目标寄存器的上一次写入还在关键路径上（长延迟运算、循环里的临时值）时才打断依赖，也许两边都能占到便宜。
