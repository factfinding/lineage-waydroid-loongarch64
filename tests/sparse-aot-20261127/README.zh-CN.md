# scimark sparse：AOT 函数单元为什么比 JIT 热区慢（2026-11-27）

## 结论

- 两边编译的都是同一个函数 `SparseCompRow_matmult`，0x67e0 到 0x6870。内层循环（每个非零元一次）的代码逐条相同：28 条指令，加上回边上 5 条信号检查。
- 差别在每行一次的外层部分：JIT 约 70 条，AOT 约 97 条。
  - 进入内层循环时，AOT 有 16 条 `move` 和一次栈存取；JIT 只有 3 条 `move`。
  - 离开内层循环时，AOT 有 13 条 `move` 和一次栈存取；JIT 只有 7 条。
  - AOT 多出的部分是一整圈寄存器轮换：x1–x17 在内层循环里外各占一套寄存器，没有空闲寄存器时就借 `$sp` 槽断开环。
- 基准计时：AOT 3.49 s，JIT 3.15 s（`sp-*/stdout.txt`）。

## 原因

JIT 热区在第一条向后的无条件跳转处结束，即 0x6868 的 `b 0x6818`，所以区域里没有末尾的 `ret`（0x686c）。两个提前返回（0x67e4、0x67ec 的 `b.lt`）和外层循环结束（0x6808 的 `b.eq`）都是区域出口。

AOT 函数单元覆盖整个 FDE 范围，包含这个 `ret`。在分配层面的模型（`register_allocation_loongarch64_test.cc` 的 `kSparse`，36 个字就是单元；去掉最后一个字就是 JIT 区域）中，按生产开关分配，加权边拷贝如下：

| 形状 | weighted |
|---|---:|
| JIT 区域（35 字） | 1727 |
| AOT 单元（36 字） | 3051 |

每个块的参数位置（`alloc-test.txt` 的 REGPARAM）显示：

- 区域里 x30（LR）始终在家位置。
- 单元里 `ret` 要用 x30，于是 x30 在所有块里占着 r23，内层循环也不例外。
- 内层循环本来就有 x1–x17 和 NZCV 同时存活，再多占一个寄存器，压力就到了 21 个寄存器的上限。
- 保守合并（Briggs/George）因此拒绝了内层循环入口、出口边上循环不变量的拷贝。x1–x17 在循环里外被分别着色，8→9 和 9→10 两条边各成了 17 个槽的轮换。

## 试过的分配器原型（无效，未提交）

原型在 `logs/sparse-aot-20261127/prototype-exit-join-cold.diff`（开发机），有两个开关：

- `exit_join_homes`：有循环时，只出不进的汇合块（这里就是 `ret`）把不参与计算的参数留在家位置。
- `cold_home_values`：只在循环外使用的家相等值，在循环里留在家位置。这里就是 x30。

| 形状 | weighted |
|---|---:|
| 单元 + exit_join | 3117 |
| 单元 + cold | 2891 |
| 单元 + 两者 | 3141 |
| JIT 区域 + 两者 | 3064 |

- cold 让内层循环入口、出口的拷贝变成 0，但轮换转移到了外层循环的边上。
- 用在 JIT 区域上，cold 反而让 1727 涨到 3064。

分配结果对输入的小变化非常敏感：合并顺序和着色启发式决定了循环不变量能否在整个循环嵌套里保持同一个寄存器。只改参数候选资格，修不稳。

## 可选的修法

1. **单元在循环之后切开尾部**：窗口里有循环时，最后一条向后跳转之后的尾部单独成为一个单元，和 JIT 区域在同一处结束。
   - sparse 的分配会和 JIT 完全一样。
   - 代价是每次调用多一次区域切换，且只限带循环的函数。
2. **分配器本身更稳**：例如让循环不变量的拷贝链优先、整体合并，或者着色时对整条链做偏好。工作量大，效果不确定。

## 后续：尾部切分实验（2026-11-27/28，未提交）

按修法 1 实现了 `berberis.unit_tail_split`：`CompileFunctionUnits` 把窗口在最后一条落在窗口内的向后跳转之后切开，尾部单独成单元。开关纳入 key，JIT 和 AOT 两侧都读取。代码在 `unit-tail-split.diff`。

- 第一次测量时只在 AOT 编译侧读开关，消费侧的 key 和产物不一致，fa-split 一次 AOT 命中都没有。现在 `p14-bench.sh` 在任何 fa 变体零命中时报错退出。
- 内核（`tail-kernels-{contract,vector}.txt`，库 `bfb32aa0`，fa-split 对 fa-prod）：
  - sparse 1.108→0.998 / 1.065→1.004；
  - bullet-fall 1.027→0.990 / 0.994→0.955；
  - lzma 1.011→1.250 / 1.007→1.243，指令数却是 i0.97。
- lzma 的剖析（`lzma-round.sh`、`lzma-funcs.txt`、`lzma-byte-loop.txt`）：切分只去掉了 `Bt4_MatchFinder_Skip` 的 4 条尾声指令，头部字节循环的两条边上却多出了经栈槽中转的交换。根因是单入边块的平凡参数被保守合并拒绝，见 `../trivial-params-20261128/README.zh-CN.md`。
- 修好分配器（`berberis.trivial_parameters`）以后再叠加切分，结果有好有坏：vector/scalar 的 sparse 快 11%，contract 的 sparse、ragdolls 和 scalar 的 lu 慢约 3%。另外，递归调用自身的 `BL` 被当成向后跳转，call_recursive 慢了 5%。因此不提交。
- 规则本身也只适合「所有 return 汇合到末尾」这一种布局。循环里或循环前的提前 return 仍留在头部。

## 文件

- `tail-round.sh`：tail split 的设备测试、内核和 insnmix 一轮。需要 `unit-tail-split.diff`。
- `lzma-round.sh`：lzma 在 fa-prod 和 fa-split 下的整次剖析（`FUNC` 设了就输出逐指令代码）。
- `sparse-round.sh`：在 contract 构建上，对比 JIT 热区（fj-prod）和 AOT 单元（fa-prod）的整次剖析，并输出按指令的反汇编（`p14-prof.py`、`p14-funcs.py`）。
  - 必须设 `BERBERIS_PROFILING=1`，否则 JIT 区域不写 perf map，样本没法归到函数。
  - `SKIP_STAGE=1` 复用上一次的暂存。
- `hot-jit.txt`、`hot-aot.txt`：最热的 JIT 区域和 AOT 单元里，外层部分和内层循环的反汇编，带样本数。
- `alloc-test.txt`：分配模型的输出（REGALLOC、REGEDGE、REGPARAM）。
