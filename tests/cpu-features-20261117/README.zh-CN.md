# 客户机 CPU 特性声明核对（2026-11-17）

## 起因

- 客户机读 `/proc/cpuinfo`（由 `FormatGuestCpuinfo` 生成）看到的特性是：`fp asimd evtstrm aes pmull sha1 sha2 crc32 atomics fphp asimdhp cpuid asimdrdm lrcpc dcpop asimddp`。
- 读 `getauxval(AT_HWCAP)`（`guest_loader_arch.cc`）得到的是 `0x1fb`，只有 FP、ASIMD、AES、PMULL、SHA1、SHA2、CRC32、ATOMICS。
- 两者不一致。cpu_features、ncnn、MNN 等库以 HWCAP 为准，只有自己解析 cpuinfo 的程序才会看到多出来的那些特性。

## 实测

探针都经 `berberis_program_runner_arm64` 运行。每个函数先冷执行一次（解释器），再执行几千次（JIT），结果和 C 参考实现、或 Python 精确有理数参考比对。

| 特性 | 代表指令 | 结果 |
|---|---|---|
| fphp / asimdhp | `fmov h`、`fadd h`、`fmul .8h`、`fcvt h` | `fmov h, w` 报 SIGILL；算术和转换只有解释器实现，而且用截断代替舍入（28798 个结果里 10003 个错，NaN 没有置静默位） |
| cpuid | `mrs midr_el1` | SIGILL |
| asimdrdm | `sqrdmlah`/`sqrdmlsh`，15 种形式 | JIT 不支持，只有解释器实现，而且实现成"先 SQRDMULH 再饱和加"：a=b=INT_MIN 或乘积正好是 .5 时差 1 |
| lrcpc | `ldapr`/`ldaprh`/`ldaprb` | 结果正确，但只有解释器实现 |
| dcpop | `dc cvap` | 结果正确，但只有解释器实现 |
| asimddp | `sdot`/`udot`，`.2s`/`.4s`、按元素，8 种形式 | 解释器和 JIT 都正确，JIT 原生翻译 |

另外核对了 libgeekbench.so：里面有 5671 条 FP16 指令、4394 条 SDOT/UDOT。但在 11-16 那轮采样里，这两类代码几乎没有被执行（`../gb7-profile-20261116/`），Geekbench 是按 HWCAP 选择代码路径的。

## 改动（Berberis）

- **统一原则**：cpuinfo 和 HWCAP 相同，只声明翻译器能正确执行、而且原生翻译的特性。
  - cpuinfo：`fp asimd evtstrm aes pmull sha1 sha2 crc32 atomics asimddp`。
  - HWCAP：`0x1001ff`，比原来多了 EVTSTRM（WFE 是提示指令，从不等待）和 ASIMDDP。
- **解释器 RDM**：四处实现都改成一次舍入、一次饱和，和 Arm ARM 伪代码、QEMU 一致（`RoundingDoublingMulAcc`），饱和时置 FPSR.QC。
- **解释器 FP16**：
  - `FpSingleToHalf` 和新增的 `FpDoubleToHalf` 按 FPCR 的四种舍入模式舍入，溢出时按模式给出无穷大或最大有限值，NaN 置静默位，开了 DN 时返回默认 NaN。
  - 向量加减乘除、乘加、`fabd`，以及标量二元运算和乘加系列，改成在 long double（LoongArch64 上是 IEEE 四精度）里精确计算后只舍入一次（`HalfResult`），精确零的符号按 IEEE 754 规则确定。
  - 复数乘加、`frecps`/`frsqrts`、取整等少见路径仍然经 float 计算：默认就近舍入模式下是正确的，有向舍入模式下可能有极少数偏差。
- **测试**：新增设备测试 `GuestCpuinfoTest.FeaturesMatchTheTranslatedSurface`。

## 修复后

- FP16（`fp16_round.c` + `fp16_check.py`）：四种舍入模式共 28798 个结果，0 处不一致。
- RDM、dotprod、LDAPR 的 24 种形式（`feature_forms.c`）：默认模式和纯解释器模式下全部正确。
- `feature_probe.c` 报告 `AT_HWCAP 0x1001ff`。

## 影响

- 声明 dotprod 之后，按 HWCAP 选路径的程序（可能包括 Geekbench）会改走 SDOT/UDOT 路径。这条路径已经验证正确，但它是否比原来的通用路径快，要部署后用实际负载来量。
