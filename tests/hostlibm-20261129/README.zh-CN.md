# guest libm 转发给主机 libm（berberis.host_libm，2026-11-29）

新开关 `berberis.host_libm`，默认关闭，不进 codegen key；`berberis.host_libm.<小写包名>` 可以按应用覆盖。
- 实现：Berberis `4f5b5e4c`。
- 最终构建：候选库 `75c4fde9`，测试程序 `8929c2d7`。
- 第一轮 `r1/` 用的是格式化之前的同一份代码（库 `f89c8543`，测试程序 `efb23aec`），只差空白和行号。

起因和结果对比见 `../libm-20261129/`：insnmix libm 慢 10 倍。主机 libm 和 guest libm 源码相同，44 个函数的结果逐位一致，所以可以直接转发。

## 做法

- **触发点**：native bridge 的 guest libm 里，`expf`、`powf` 是 4 字节的桩，由 guest libm 的构造函数拦截（`native_bridge_intercept_symbol` 到 `InterceptGuestSymbol`），原来走 C++ 边界。
- **登记**：拦截 `expf` 时，`ForwardGuestLibm` 经 `/proc/self/maps` 找到桩所在的文件，读它的 `.dynsym`，把下面 42 个函数按 guest 地址像代理符号一样登记，各带标准 trampoline 供 C++ 路径用：
  - 双精度：sin、cos、tan、asin、acos、atan、sinh、cosh、tanh、exp、exp2、expm1、log、log2、log10、log1p、cbrt、atan2、pow、hypot、fmod、sincos。
  - 单精度：上面每个函数对应的 f 版本。
  - 每个链接器命名空间里的 guest libm 实例都会各自登记一次。
- **入口**：这 42 个函数和两个桩都由 `MakeTrampolineCallable` 换成各自的 `berberis_entry_HostLibm_*`（`runtime/arm64/host_libm_loongarch64.cc`）。入口做三件事：
  - 从 d0/d1（单精度是 s0/s1）取参数，sincos 另取 x0/x1，然后调用主机函数；
  - 按标准 trampoline 的方式写回结果：只写 v0 的低 8 字节（单精度 4 字节），其余不动；
  - 经 `berberis_LeafHostCallReturn` 分发到 LR。
- **FCSR 不切换**：主机函数按 guest 的舍入模式计算，产生的异常标志成为 guest 标志（开了延迟标志时是待结算标志），和 ARM 上 guest libm 的行为一样。
- **没有故障恢复**：只有 sincos 有指针参数，传空指针会崩溃，和在 ARM 上一样。
- **开关关闭时**什么都不登记，guest 代码照旧运行，按应用关闭也是如此。

## 结果

perf stat，候选库通过 `LD_LIBRARY_PATH` 加载，设备属性不变；`r1/` 重复 3 次，取中位数。

| 用例 | 开关关 | 开关开 | 比值 |
|---|---:|---:|---:|
| insnmix libm，每次迭代的周期 | 322.3 | **97.8** | **0.303** |
| insnmix libm，每次迭代的指令 | 1126.1 | 377.7 | |
| bullet fall（`bullet 1 20`） | 8.218G | 8.018G | 0.976 |
| bullet ragdolls（`bullet 3 20`） | 6.466G | 6.269G | 0.969 |
| scimark fft 4096 | 5.933G | 5.870G | 0.989 |
| insnmix call | 3.319G | 3.284G | 0.989 |
| insnmix int_alu | 2.743G | 2.703G | 0.985 |
| insnmix libc_memcpy，每次迭代的周期 | 38.8 | 39.3 | 1.013 |

- **insnmix libm**：快了 3.3 倍，和原生（32.1 周期、143 条指令）的差距从 10 倍降到 3 倍。
  - 剩下的主要是调用本身的开销。每次迭代比原生多 235 条指令，即每次调用约 117 条。
  - 这和 libc_memcpy 的叶入口相同（208 比 100），都花在区域出口、翻译后的 PLT、分发，以及 guest 寄存器的写回和读回上。
- **bullet**：调用 sinf、cosf、fmodf、atan2f、acosf、asinf、powf，快了 2–3%。
- **其余用例**：变化在 ±1.5% 的噪声以内。scimark 只在 FFT 初始化时调用 sin。
- **最终构建**（`final/`，各跑 1 次）：libm 是 324.5 对 98.1，比值 0.302。bullet fall 那次关开关的结果是 9.594G，比 r1 的三次都高，属于单次离群值，结论以 r1 为准。

## 测试

- **定向测试**：`HostLibm*`、`LeafHostCall*`、`HostBridgeBoundary*` 共 20 项，全部通过，r1 和最终构建都跑了。新增 4 项：
  - 登记需要开关、主机函数和函数名三者都对上；
  - 44 个入口与 C++ 边界逐一比较，每个 12 组输入，含 NaN、无穷、有符号零、次正规数：寄存器和缓冲区都相同，结果等于直接调用主机函数；
  - 返回时分发到 LR，有待处理信号时退出；
  - 把系统镜像里的 guest libm 映射进测试进程，检查 `ForwardGuestLibm` 的登记和调用，以及开关关闭、名字不对、偏移不对时都不登记。
- **完整设备套件**：设备默认属性下 4496 项全过，`BERBERIS_HOST_LIBM=1` 下也是 4496 项全过（`r1/suites.txt`）。这次那个已知不稳定的 `CallInliningTest` 也通过了。
- **libmcmp**（`../libm-20261129/libmcmp.c`，guest 端开开关）：
  - 44 个函数仍然全部与主机逐位相同，结果哈希和不转发时的 guest 运行完全一样（`r1/libmcmp-on.txt`）。
  - 这说明 42 个入口的参数和结果在真实 guest 进程里都传对了。
  - 再用 `LIBMCMP_PLAIN=1` 直接调用 `expf`、`powf` 的桩，开关关、开时也都与主机相同（`r1/libmcmp-stubs-*.txt`）。

## 文件

- `hostlibm-round.sh`：一轮完整测试，在开发机的 `~/aosp-la64` 下运行，设备要空闲。
  - 包括定向测试、两种模式的完整套件、libmcmp，以及 insnmix、bullet、scimark 的 perf stat。
  - 完整套件在设备后台运行并轮询结束标记，因为直接通过 ssh 跑时，运行结束后 ssh 曾两次卡住不返回。
  - `SKIP_SUITES=1` 跳过完整套件。
- `summarize.py`：汇总 `perf-stat.txt`，取中位数。
- `r1/`、`final/`：两轮的结果。`final/final-round.sh` 是去掉 libmcmp、只跑 1 次的版本。

## 后续

- **部署**：换上库，并持久化 `berberis.host_libm=1`。
- **调用本身的开销**：现在 libm 和 memcpy 每次调用都多约 110–120 条指令。如果实际应用里这类调用很多，可以重新评估在翻译代码里直接调用主机函数的做法（之前说的做法 B）。
