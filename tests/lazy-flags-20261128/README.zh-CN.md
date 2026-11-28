# 惰性 NZCV 与死参数（2026-11-28）

三个新开关，都默认关闭，纳入 codegen key，由 JIT 和 AOT 两侧读取：

- `berberis.lazy_flags`：设置标志的节点不再立刻算出 NZCV，只记下“配方”（运算、宽度、形式和两个操作数），需要 NZCV 的地方再算。只在有 LBT 的主机、不用 MachineIR 的统一后端里生效。设计见 `../../docs/BERBERIS_LAZY_FLAGS_DESIGN_20261128.zh-CN.md`。
- `berberis.dead_parameters`：边不再往块里没人读的参数复制值。
- `berberis.loop_alignment`：循环头按 16 字节对齐。第一轮在三个精简开关之上加它：内核 JIT 0.961 / 0.969 / 0.962 变成 0.957 / 0.975 / 0.968，insnmix 持平（0.990）。没有效果，保持关闭。

四轮测量的最终版本是 `r4/lazy-v6.diff`（库 `775af043`），分两次提交：Berberis `bd9600c0` 是 `../lean-code-20261128/` 的三个代码精简开关，`69856d53` 是这里的三个开关。提交后重建的库仍是 `775af043`。

## 实现

- **分析**（`optimizing_translator/lazy_flags.cc`）：
  - SUBS/ADDS 的结果如果有人读，而且在第一次读标志之前算出，就用结果形式（a = 结果，b = 右操作数），否则用操作数形式。读作数字的值（ADC/SBC 的进位、CCMP、MRS NZCV）保持原样。
  - NZCV 块参数用乐观不动点决定：所有入边都算同一个配方时为惰性；最热的配方权重大于其余之和时为 tag；否则保留为数字。
  - tag 是一个寄存器，里面是 NZCV 本身，或者是 `kFlagsTag`（16），表示“按配方算”。
- **分配**（`native_allocation.cc`）：惰性值不占寄存器。任何一次使用 NZCV，都同时延长两个操作数的活跃区间。
- **发射**（`unified_native.cc`）：
  - 条件直接比较操作数，例如 `slt`、`sltu`，或 `sub` 加 `sltui`。
  - 块以“设置标志 + `b.cond`”结尾时，整个分支融合成一条比较分支：64 位的 EQ/NE 用 `beq`/`bne a, b`，有符号用 `blt`/`bge`，无符号用 `bltu`/`bgeu`，只看结果是否为零或符号时用 `beqz`/`bnez`/`blt r, $zero`。
  - 出口、流向保留 NZCV 的参数的边、以及数字用途，用 LBT 序列算出 NZCV。如果目标是一个没有别的拷贝要读的寄存器，结果直接写进去。
  - 流向死的 NZCV 参数的边什么都不算。
- **恢复**：NZCV 槽可以是 `kFlags` 位置（恢复表 kind 6，表的 magic 不变，旧的解码器会拒绝 kind 6）。信号处理时用 `EvaluateFlags` 在 C++ 里按配方计算，tag 从寄存器或溢出槽读。
- **汇编器**：新增 `add.w`、`sub.w`、`slt`、`blt`、`bge`，编码都用设备上的 GNU as 2.47 核对过。

## 四轮测量

数值是内核几何平均，相对 fj-prod（生产开关下的 JIT 热区域），小于 1 更快；每格写 JIT / AOT 函数单元。“全开”是三个精简开关加 `lazy_flags`：第一轮还加了 `loop_alignment`，第二轮起改加 `dead_parameters`。

| 轮次（库） | 配置 | contract | vector | scalar | insnmix |
|---|---|---:|---:|---:|---:|
| 1（`6575035e`） | lazy | 0.955 / 0.961 | 0.964 / 0.961 | 0.940 / 0.949 | 0.983 / 0.985 |
| | 全开（含 align） | 0.909 / 0.907 | 0.914 / 0.912 | 0.888 / 0.886 | 0.971 / 0.977 |
| 2（`f4ffe0ee`） | dead | 0.996 / 0.987 | 1.003 / 1.001 | 1.001 / 1.007 | 0.986 / 0.979 |
| | lazy | 0.945 / 0.945 | 0.954 / 0.956 | 0.934 / 0.932 | 0.947 / 0.949 |
| | 精简 + lazy | 0.904 / 0.901 | 0.900 / 0.900 | 0.880 / 0.889 | 0.941 / 0.944 |
| | 全开 | 0.894 / 0.889 | 0.901 / 0.897 | 0.877 / 0.883 | 0.930 / 0.933 |
| 3（`61002c4b`） | lazy | 0.956 / 0.955 | 0.961 / 0.965 | 0.935 / 0.948 | 0.945 / 0.950 |
| | 全开 | 0.901 / 0.908 | 0.912 / 0.906 | 0.886 / 0.885 | 0.926 / 0.928 |
| **4（`775af043`）** | **lazy** | **0.923 / 0.922** | **0.932 / 0.931** | **0.915 / 0.903** | **0.924 / 0.928** |
| | **全开** | **0.876 / 0.868** | **0.885 / 0.872** | **0.842 / 0.839** | **0.897 / 0.893** |

AOT 生产配置在四轮里都在 0.989–1.011 之间。

第四轮全开时提升最大的内核：sparse 0.67–0.75，scalar lu 0.70–0.71，scalar ControlLoops-dbl 0.72–0.73，lzma 的 AOT 0.77–0.78。insnmix 里 load_indexed 0.56，constants 0.66，select 0.72，int_alu 0.75。完整表格在 `r4/kernels-*.txt` 和 `r4/insnmix-vector.txt`。

每轮之间改了什么：

1. **第一轮**：insnmix 的 bitfield、fp_fma、int_alu 慢 7–19%，指令数反而增加（`r1/bitfield-*.txt`）。原因是这些循环没有访存，循环头的 NZCV 参数在下一次 `cmp` 之前没人读，回边却每次迭代都用 LBT 算出 NZCV 存回 home。
2. **第二轮**：流向死 NZCV 参数的边不再计算；新增 `dead_parameters`，把同样的处理推广到所有槽。上面三项恢复到 0.85–1.00。
3. **第三轮**：试了一个代价模型，没有效果，已撤回（`r3/lazy-v5.diff`）。
   - 做法：只有入边省下的计算多于出口等处仍要做的计算（再加上 tag 自身的开销）时，NZCV 参数才保持惰性或打 tag。
   - 目标是 AOT 下的 mix-call：只开 lazy 时 1.022，生产配置 0.930。
   - 结果：mix-call 的指令数降了，时间反而变成 1.206；内核也比第二轮慢约 1%，主要是 AOT 下的 sparse。
4. **第四轮**：分析恢复第二轮的规则，改了三处代码生成：比较分支融合；`ne` 求值改成 `sltu dst, $zero, x`；常数 0 用 `$zero`；NZCV 直接写入目标寄存器。

## mix-call（`mixcall/`）

`for (...) s = leaf(s, i)`：AOT 下循环头和 `leaf` 是两个函数单元，每次迭代要经过两次分发。

`mixcall/prof.sh` 对第三轮的 AOT 生产配置和只开 lazy 做了整次剖析，`hot.py` 把样本对到指令上（`hot-*.txt`）。lazy 的热循环里每次迭代有两处浪费，`perf stat` 显示周期多了 20%，指令只多 6.5%：

1. guest 的 `b.ne` 变成 `sub.d; sltui; xori; bne` 四条，一条 `bne` 就够；
2. 回边把 NZCV 存进栈上的临时槽，再读回寄存器。

第四轮修掉这两处以后的 mix-call（`r4/mix-call-perf-stat.txt`，三次平均）：

| AOT 配置 | 时间 | 指令 | 周期 |
|---|---:|---:|---:|
| 生产配置 | 0.928 | 9.49G | 2.30G |
| 只开 lazy | 1.105 | 10.25G | 2.59G |
| 全开 | 0.920 | 9.65G | 2.29G |

只开 lazy 时仍多 8% 指令：循环头的 NZCV 参数打了 tag，`bl` 出口每次迭代都要检查 tag 并按配方重算。全开时这部分被精简开关抵消，和生产配置持平。

## 测试

- 主机：`berberis_host_tests` 的 LoongArch64 汇编器测试 42 项，包括 `EncodesWordArithmeticAndSignedCompare` 和 `EncodesSignedBranches`。
- 设备：
  - 第四轮测试程序 `5d8e1b52` 在 lazy、lazy-stub（冷桩恢复）、lazy-lean（lazy 加三个精简开关和 dead）三种模式下各 4487 项全过（`r4/suites.txt`）；default 和 production 两种模式见 `r4/suites-default.txt`。
  - 新增的测试：
    - `RecoveryMapTest`：`EvaluateFlags` 对照 128 位参考实现和设备上的 LBT 序列；`kFlags` 位置的往返；按配方恢复惰性值和 tag 值。
    - `RecoveryTableTest.FlagsLocationsRoundTripAcrossRecords`。
    - `RegisterAllocationQuality.LazyFlagsTagTheCountedLoop`，以及 `LazyFlagsOnKernels`（各内核的惰性节点和参数计数，`REGFLAGS`）。
    - `UnifiedNativeTest.LazyFlagsRecoverTaggedLoopFlags`：计数循环里的访存出错，冷桩和数据表两种恢复都要对。
    - `UnifiedNativeTest.LazyFlagsBranchOnTheirOperands`：16 个条件码、两种宽度，覆盖 CMP/CMN/SUBS/ADDS/立即数/TST，另有三种计数循环，和解释器做差分对比。

## 还没解决的

- sor：只开 lazy 慢 3–5%，全开 0.995–1.016。指令数更少，静态代码几乎一样，像是布局问题。
- fp_div_sqrt：第四轮慢 4–7%，指令少 7–15%。这个循环受除法延迟限制，像是布局变了。
- fp_convert：全开时 1.03。
- mix-call：只开 lazy 时 AOT 慢 19%，见上一节。可以只对打 tag 这一步加代价判断。

## 文件

- `lazy-round.sh`：第一轮。`r2/round2.sh`、`r3/round3.sh`、`r4/round4.sh`：后面三轮。每轮都是设备测试、内核（`p14-bench.sh`）和 insnmix。
- `r*/kernels-*.txt`、`r*/insnmix-vector.txt`、`r*/suites.txt`：各轮结果。
- `r3/lazy-v5.diff`：撤回的代价模型。`r4/lazy-v6.diff`：提交的版本（含精简开关）。
- `mixcall/`：mix-call 的剖析脚本和结果。
