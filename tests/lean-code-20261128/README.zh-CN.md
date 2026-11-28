# 精简生成代码的三个开关（2026-11-28）

三个开关都默认关闭，纳入 codegen key，由 JIT 和 AOT 两侧读取。代码在 `lean-code.diff`，提交为 Berberis `bd9600c0`。和惰性标志一起测量、部署的结果见 `../lazy-flags-20261128/`。

- `berberis.compact_branches`：向前的条件跳转不再预留一个字（`ori $zero, $zero, 0`）。
  - 原来每个侧出口和向前跳转后面都有这条 nop，防止跳转超出 16 位偏移时无法原地改写成长跳转。
  - 现在在 `Finalize` 时检查：如果有跳转够不着目标，`out_of_range()` 返回真；`TryUnifiedNative` 用 `MachineCode::Rewind` 丢掉已发射的代码，带预留字重新发射一遍。只有超过 128 KiB 的区域才会走到这一步。
  - 开了诊断时，重发射前会恢复诊断计数。
- `berberis.narrow_results`：标志位、条件、`kEqual`、`kUlt` 的 32 位结果不再做 `bstrpick.d 31, 0`，因为它们本来就小于 2^32。
- `berberis.fp_memory_direct`：只在有 UAL 的主机上启用，和 16 字节 VLD 的条件相同。
  - D 寄存器加载改为 `fld.d` 加 `vinsgr2vr.d $zero, 1`，原来是 `ld.d`、`vxor`、`vinsgr2vr.d`。
  - S、D、Q 存储改为 `fst.s`、`fst.d`、`vstelm.d`，原来经过 GPR 中转；Q 存储仍然拆成两次访存、两个恢复点。
  - 依据是 3A6000 上的实测（`../lbt-latency-20261128/`）：GPR 到向量寄存器要 3 个周期，新写法少一条指令、少一个周期。

汇编器的新编码（`fld.d`、`fst.d`、`fst.s`、`vstelm.d`）都用设备上的 GNU as 2.47 核对过。新增的主机测试 `CompactConditionalLabelsReportOutOfRange` 和 `EncodesScalarFpMemoryAccesses` 都在 `berberis_host_tests` 里。

## 结果

库 `5be1d43d`，相对 fj-prod，小于 1 更快。设备测试 6 种模式（default、production、compact、narrow、direct、all）各 4478 项全过（`suites.txt`）。

| | contract | vector | scalar |
|---|---:|---:|---:|
| fa-prod | 0.992 | 1.001 | 1.011 |
| fj-compact / fa-compact | 0.986 / 0.973 | 0.992 / 0.988 | 0.986 / 0.993 |
| fj-narrow / fa-narrow | 0.990 / 0.987 | 0.997 / 0.998 | 0.999 / 1.003 |
| fj-direct / fa-direct | 0.975 / 0.969 | 0.982 / 0.985 | 0.988 / 0.995 |
| fj-all / fa-all | 0.958 / 0.948 | 0.972 / 0.963 | 0.961 / 0.972 |

- 三项合起来，JIT 和 AOT 各快约 4%（fa-all 相对 fa-prod 为 0.956、0.962、0.961）。fft、lu、sparse、ControlLoops、IndirectAddressing 都快 5–13%。
- sor 是例外：单开 compact 或 direct 时，vector/scalar 慢 2.6–3.6%；三项一起开时为 1.003–1.008。指令数是 i0.88，说明执行的指令少了，问题不在指令数。
- insnmix（`insnmix-vector.txt`）：fj-all 和 fa-all 的几何平均为 0.992 / 0.986。
  - compact 带来大幅双向变化：load_indexed 0.84、fp_add_mul 0.87；constants 1.08、fp_div_sqrt 1.06、int_alu 1.06、select 1.05。
  - 这几项的指令数都下降了，像是循环头的对齐变了，和之前 scalar lu 循环头从 0x530 移到 0x52c 慢 3% 是同一类问题。因此加了 `berberis.loop_alignment`，见 `../lazy-flags-20261128/`。

## 开销分类

`overhead.txt` 由 `overhead-round.sh` 生成：在每个构建上对每个内核做整次剖析，变体是 fj-prod 和 fj-all，再用 `../loop-inv-20261128/p14-overhead.py` 按宿主指令类别统计样本。

- 一次运行不足 2 秒的内核要用 `DUMP=0.4`，否则代码转储前进程已经退出。
- 样本会因采样偏移落在后一条指令上，例如条件跳转后的 nop 会分到跳转的周期。所以各列只能看大概。

生产配置下的样本占比：

| 类别 | 占比 | 突出的内核 |
|---|---|---|
| FP 高半清零（`vxor` 加 `vinsgr2vr`/`vextrins`） | 0–41% | sor 30–41%，IndirectAddressing 17–22%，sparse 13–17%，fft 14% |
| 标志位（LBT 运算、`armmfflag` 序列、`setarmj`） | 6–19% | lzma 19%，IndirectAddressing-dbl 14%，sparse 13–14% |
| 跳转后的 nop | 2–23% | |
| 地址清洗 | 0–20% | |
| 回边信号检查 | 0–11% | |
| 寄存器复制 | 0–20% | montecarlo 17–20% |

开 all 以后，nop 归零，FP 加载那一侧的清零也少了。FP 结果那一侧（`vxor`+`vextrins`）还在：sor 的 fp_upper 仍有 11–37%，这是下一个目标。

## 文件

- `lean-round.sh`：设备测试、内核和 insnmix 一轮。
- `build.sh`：打补丁、格式化、编译库和测试，并跑主机上的汇编器测试。
- `build-tests.sh`：同上，但只编测试程序，不重新链接正在被测量的库。
- `overhead-round.sh`：开销分类采样。
- `kernels-*.txt`、`insnmix-vector.txt`、`suites.txt`、`overhead.txt`：结果。
