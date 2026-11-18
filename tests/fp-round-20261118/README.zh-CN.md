# 取整、定点转换、UCVTF X 和 FCVTL/FCVTN 原生化（2026-11-18）

接 `tests/fp-estimate-20261117/`。普通的向量 FCVTZS/SCVTF 早就是原生实现；仍走精确逐通道路径的是 FRINT、定点转换、64 位 UCVTF 和向量精度转换。

## 热度（`gb-cvt.py`，2026-11-16 的 Geekbench profile）

指标是采样落在"包含这类指令的代码区"的比例，不是这几条指令本身的耗时。

| 类别 | 热点单项 |
|---|---|
| FRINT 取整 | HDR 57–61%，Asset Compression 34–36%，Ray Tracer 8–13%，Audio Encoder 6% |
| 定点转换 | Photo Library 24%，Ray Tracer 4–5% |
| UCVTF 从 X | Navigation 19% |
| FCVTL/FCVTN | PDF、Audio Encoder 约 3% |

静态计数见 `count_cvt.txt`。

## LoongArch 语义（设备实测）

- `la_round_probe.txt`：`vfrint*` 对非整数输入报 inexact。ARM 的 FRINTN/P/M/Z/A/I 不报 IXC，只有 FRINTX 报。sNaN 两边都报 invalid 并静默化。`vftint*` 超范围时饱和，NaN 返回 0，和 ARM 一致。
- `la_cvt_probe.txt`：`vfcvt.s.d vd, vj, vk` 的低半来自 vk、高半来自 vj；`vpackev.d` 的结果是 d[0]=vk.d[0]、d[1]=vj.d[0]。
- `la_narrow_probe.txt`：`vfcvt.s.d` 和标量 `fcvt.s.d` 对 sNaN、qNaN 的载荷和溢出处理完全一致，也和 ARM 一致。

## 四个开关（Berberis `a0b36c40`，都是精确实现，代码里默认关，都需要 `native_fp`）

- **`berberis.native_fp_round`**：FRINTN/P/M/Z/I 用 `vfrintrne/rp/rm/rz/vfrint`，FRINTX 用 `vfrint`。因为 LoongArch 会多报 inexact，除 FRINTX 外只在客户机 IXC 已经置位时走原生。IXC 已置位是指 FPSR 值里已有，或者在 lazy/延迟 Flags 模式下宿主 Flags 里已经挂着。IXC 是累积标志，这时多报一次观察不到；否则走精确路径。FRINTA 仍走精确路径。
- **`berberis.native_fp_fixed`**：
  - SCVTF/UCVTF #fbits：先转换，再乘 2^-fbits。非零整数乘完仍 ≥ 2^-64，所以乘法精确；Cause 在乘法之前取。
  - FCVTZS/FCVTZU #fbits：先乘 2^fbits（精确）再截断。|x| ≥ 2^64 的通道可能在乘法中溢出，走精确路径。
- **`berberis.native_ucvtf64`**：标量 UCVTF 从 X 寄存器。
  - 双精度用 `vffint.d.lu`。
  - 单精度：小于 2^63 按有符号转换；更大的值先右移一位并保留粘滞位，转换后再乘 2，和 ARM 一样只舍入一次。
- **`berberis.native_fp_vconvert`**：
  - FCVTL/FCVTL2 用 `vfcvtl/vfcvth.d.s`。
  - FCVTN/FCVTN2 用 `vfcvt.s.d`，把源转换到两个半区；FCVTN2 再把结果拼到旧目标寄存器的低半部之上。
  - UFC 偏差和原生 FP 已有的说明相同。
  - 只开 FZ 时没有向量版本的处理，交给精确路径。

**缓存键开关表扩到第二个字。** 第一个字已经满了 64 项，新开关放在 `kLiteCodegenOptions2`。`OptionBits()` 改为返回 `{low, high}` 两个字，下面这些地方都带上了第二个字：
- AOT 配置摘要、FileKey 缓存；
- 本地编译请求；
- 系统请求 `SystemRequest`（加 `flags_high`，协议号 BATOSYS3，64 字节）；
- worker 参数、`berberis_aot compile --flags-high=`；
- 持久 JIT 缓存键。

`berberis_aot` 和 worker 都只是这个库的启动器，所以只部署库就够了。

## 结果（ns/元素，候选库 `058c5a69`，和最终库 `44541f11` 只差格式；设备上有应用在跑，负载约 5）

| 写法 | 部署库 `23986649` | 候选库全开 |
|---|---|---|
| frintm/frintn/frintz 4s、floorf | 7–8 | 1.1–1.3 |
| scvtf #8 4s | 8 | 1.0 |
| fcvtzs #8 4s | 6.5–7 | 2.3–2.9 |
| fcvtn + fcvtn2 | 11 | 1.3–1.8 |
| fcvtl + fcvtl2 | 5–9 | 1.2–1.7 |
| 标量 ucvtf s, x / d, x（`ucvtf_probe.c`） | 15.4 | 4.5–4.9 / 2.5 |

- 所有校验和都和部署库一致。每个开关单独打开时，只有它负责的形式变快（`bench.txt`）。
- `round_probe.c` 里的 `ucvtf s, x` 循环被编译器向量化成了 `ucvtf 2d` + `fcvtn`，所以靠 vconvert 变快。标量形式另用内联汇编的 `ucvtf_probe.c` 测（`bench-ucvtf.txt`）。

## 正确性

- `NativeFpTest.*` 共 35 项全部通过。新增：
  - `ConvertRoundMatchesExactPath`、`ConvertRoundProductionMatchesExactPath`：
    - 56 种形式，包括 FRINTA 和 FCVTL/FCVTN 的四种；
    - 7 种 FPCR，每种 2048 组样本，其中一半样本的 FPSR.IXC 预先置位；
    - 结果和 FPSR 与精确路径逐位一致，只有 FCVTN 允许 UFC 偏差。
  - 开关表第二个字的键检查。
  - `MappedAotTest`：第二个字能完整往返，并会改变 FileKey。
- AOT、映射和 verity 测试全部通过。
- 新测试还抓到一个 bug：`vfcvt.s.d` 的基址最初写成了 `vfcvt.h.s`。
- 完整设备测试：共 4452 项，4429 项通过，跳过 23 项，0 项失败。最终格式化后的测试二进制重新跑了浮点和 AOT 测试，124 项通过。
