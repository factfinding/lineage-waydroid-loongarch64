# berberis.trivial_parameters：单入边块的参数直接沿用实参的位置（2026-11-28）

## 结论

- 新开关 `berberis.trivial_parameters`：代码里默认关，纳入 codegen key（`kLiteCodegenOptions2`），JIT 和 AOT 两侧都读取。
- 设备全量测试：默认、生产开关、生产开关加本开关三种模式各 4478 项，全部通过（`suites.txt`）。
- 内核基准（相对 fj-prod，三套构建各 3 轮）：

| 变体 | contract | vector | scalar |
|---|---:|---:|---:|
| fa-prod（AOT，生产开关） | 1.005 | 0.999 | 1.017 |
| fj-triv（JIT + 本开关） | 0.994 | 0.988 | 0.994 |
| fa-triv（AOT + 本开关） | 0.984 | 0.988 | 1.001 |

- AOT 打开后约快 2%。lzma 从 1.017 / 1.005 / 1.051 降到 0.950 / 0.945 / 0.955，contract 的 sparse 从 1.104 降到 0.959，bullet-fall 约快 4%。
- JIT 打开后 vector/scalar 的 sparse 是 0.920 / 0.922，bullet-fall 约快 3%。
- insnmix（vector）中性：fj-triv 0.999，fa-triv 0.989（fa-prod 也是 0.989）。
- 唯一明显的回退是 scalar 的 lu 在 JIT 下 1.030，原因是代码对齐，不是分配质量，见下文。

## 背景：lzma 在 unit_tail_split 下慢了 25%

`berberis.unit_tail_split` 的实验见 `../sparse-aot-20261127/README.zh-CN.md`：它把函数单元在最后一条向后跳转之后切开。lzma 的编码时间因此从 1.30 s 升到 1.67 s，解码不变。

- 逐函数剖析（`../sparse-aot-20261127/lzma-funcs.txt`）：多出来的时间全在 `Bt4_MatchFinder_Skip`，613 ms 升到 908 ms。
- 切分只去掉了这个函数末尾 4 条尾声指令，样本却都在头部单元里。
- 头部的逐字节比较循环（0x12418 是循环头，0x12420 是循环体）在两条边上各把 `$a2` 和 `[$sp+16]` 交换一次，交换又借 `[$sp+32]` 中转（`../sparse-aot-20261127/lzma-byte-loop.txt`）。每次迭代形成一串「存了马上读」的 store-forwarding 依赖。指令数少了 3%，时间多了 28%。

## 原因

- 区域 IR 是块参数 SSA：每个块为每个 guest 槽都有一个参数，跨块的值都经过边上的复制传递。
- 只有一条入边的块，它的参数全是平凡 φ，等于那条边的实参。
- 分配器在着色前按权重做保守合并（Briggs/George）。压力高时这些平凡复制也被拒绝，两边分别着色，结果在循环头和循环体之间来回交换。
- 0x12420 的唯一前驱就是循环头，交换完全是多余的。

LLVM、GCC 用最小 SSA，不会产生这种 φ，也不用保守测试来决定是否合并。

## 做法

`NativeAllocationOptions::trivial_parameters`（`optimizing_translator/native_allocation.cc`）：

- 进入只有一条入边的块的复制，按原来的权重顺序和其他复制一起处理，但不做 Briggs/George 测试，只检查冲突。
- 值只在本块内活跃，所以实参和参数天然不冲突。这样的合并就是复制传播，任何一点的活跃值数都不变。
- 第一版先合并所有平凡复制，再处理其余复制。结果 sor 的加权代价从 392 涨到 1764：合并后的大组度数太高，中层循环回边上的 13 个复制都被保守测试拒绝了。按权重顺序处理以后，更热的回边先合并，问题消失。

分配模型（`alloc-test.txt`，`register_allocation_loongarch64_test.cc`），加权边复制：

| 区域 | gprs21 全开 | + trivial |
|---|---:|---:|
| lu | 2129 | 1965 |
| fft | 4532 | 1908 |
| fft-accumulate | 46 | 46 |
| sor | 392 | 392 |
| montecarlo | 11 | 11 |
| sparse（含 `ret` 的单元） | 3533 | 1297 |
| lzma skip 单元（生产开关） | 71610 | 33390 |
| lzma skip 去掉尾声（生产开关） | 56967 | 31502 |

新测试 `TrivialParametersKeepTheirArgumentsLocations` 检查以下几点：

- 字节循环两条边上的复制为 0。
- 所有单入边的边上，没有寄存器或栈槽之间的复制，同一个值传给两个槽的情况除外。
- 加权代价下降。

`ScalableAllocationIsIdentical` 加了两个带 trivial 的配置，可扩展分配仍和原始分配逐位一致。

## scalar lu 的 JIT 回退：对齐

- 稳态每次 0.338 s 升到 0.348 s，三轮一致，指令数不变。
- 剖析（`prof-pair.sh`）显示是同一个热区域 0x5cb4+328。最内层 jj 循环两边逐条相同，只是寄存器名不同（`lu-scalar-loop.txt`）。
- 本开关让区域前面少了一条指令，循环头从偏移 0x530（16 字节对齐）移到 0x52c。
- 同一个 lu 用 AOT 时反而从 0.345 s 降到 0.336 s。
- 循环头对齐可以作为单独的优化来做。

## unit_tail_split 叠加的结果（不提交）

本轮的 `split` 配置是 trivial 再加 `unit_tail_split`，代码在 `../sparse-aot-20261127/unit-tail-split.diff`，库 `ded36abe`。相对 fa-triv：

- 好的：vector/scalar 的 sparse 从 1.035 降到 0.920 / 0.918；fft 0.962 降到 0.951。
- 差的：contract 的 sparse 从 0.959 升到 0.992；contract 的 bullet-ragdolls 从 0.983 升到 1.010；scalar 的 lu 从 0.993 升到 1.025。insnmix 的 call_recursive 从 0.926 升到 0.970，因为递归调用自身的 `BL` 被当成了向后跳转。
- 结论：有好有坏，不提交。

sparse 在 vector/scalar 上剩下的问题：x30 跨越内层循环、循环里却不用它，还占着寄存器。这要在分配器里解决（循环边界切分，或让这类等于 home 的值优先溢出），不靠切单元。

## 后续

1. 推广到 Braun 式平凡 φ：循环头上一个槽的参数，如果入边传来的要么是同一个值、要么是它自己（循环不变量），也直接合并。
2. 跨越循环、循环里不用的值（x30、callee-saved），在循环边界放回 home。
3. `ParallelCopy` 的环改用 `$t1` 中转，不再借栈槽。
4. 循环头 16 字节对齐。
5. 写入不用的 home 参数的边复制（lzma 循环回边上每次迭代的 NZCV `st.h`）。

## 文件

- `trivial-round.sh`：四种模式的设备测试，然后 p14 内核（prod / triv / split）和 insnmix。`split` 模式和 `split` 配置需要 `unit-tail-split.diff`；不打补丁时，它们和 trivial 相同。
- `prof-pair.sh`：用某次 p14-bench 留在设备上的暂存，对两个变体做整次剖析和逐指令对比。
- `kernels-{contract,vector,scalar}.txt`、`insnmix-vector.txt`：基准汇总，库 `ded36abe`。
- `alloc-test.txt`：分配模型输出，只含 trivial 的库 `95e1d85a`。
- `suites.txt`：设备测试摘要。前一段是带 tail split 的库，各 4479 项；后一段只含 trivial，各 4478 项。
- `lu-scalar-loop.txt`：scalar lu 最内层循环的两份代码。
