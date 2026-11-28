# 主机叶函数快速调用（berberis.leaf_host_calls，2026-11-28）

新开关 `berberis.leaf_host_calls`，默认关闭，不进 codegen key。它只改调用登记时选用的入口，生成的代码不变。实现在 Berberis `99394a35`，候选库 `d045221e`，测试程序 `1c7ac15c`。

## 起因（`libcost/`）

在已部署的库 `775af043` 上，insnmix 的 libc_memcpy 比原生慢 9.3 倍。这个用例每次迭代调用一次 32–63 字节的 memcpy（`perf-stat.txt`，`split-*.txt`，`where-*.txt`）：

| | 每次迭代周期 | 指令 | IPC |
|---|---:|---:|---:|
| 原生 | 22.2 | 100 | 4.5 |
| 翻译 | 209 | 498 | 2.4 |

guest 的 memcpy 并不翻译，而是由 `libberberis_proxy_libc` 转给主机 bionic 的 memcpy。样本分布如下：

- 主机 memcpy 本身：33%。
- 翻译代码：36%，包括循环、PLT，以及返回时的分发。
- Berberis 运行时：24%。其中 `RunHostCallFromGuest` 6.4%，`berberis_entry_WrappedHostCall` 4.3%，`berberis_GetDispatchAddress` 3.0%，表查询 `AllocateIfNecessary` 2.2%，`ReconcileHostFpFlagsBeforeGeneratedCode` 1.6%。
- 代理库的 marshaller：5%。
- TLS 查找：2%。

所以这个用例测的其实是一次 guest→主机调用的固定开销，每次调用多出约 400 条指令。

libm 用例（sin 加 exp）是另一回事：82% 的样本落在 guest libm 的系统 AOT 代码里，慢在翻译代码本身，与主机调用无关。`where-libm.txt` 的 AOT 部分有效；它开头的主机符号是用后来的构建解析的，可以忽略（只占 0.1%）。

## 实现

`IsMaskNeutralMemoryCall` 列出了 8 个已审计的 libc 叶函数：memcpy、memmove、memset、memcmp、strlen、strnlen、strcmp、strncmp。代理 libc 以函数本名登记其中之一，并且开关打开时，翻译缓存里放的入口就从 `berberis_entry_WrappedHostCall` 换成该函数自己的 `berberis_entry_LeafHostCall_*`（`runtime_library_loongarch64.cc`）。

入口做的事：

1. 写 `insn_addr`（包装地址），标记线程已离开生成代码，把 `$sp` 记入新字段 `ThreadState::leaf_host_call_sp`。
2. 按 C 原型从 x0..x2 取参数（memset 的 int 做符号扩展），调用主机函数。
3. 按标准 trampoline 的方式写回结果：指针和 size_t 写满 x0，int 只写低 32 位。
4. 清 `leaf_host_call_sp`，取 LR，再像区域的间接出口那样查主表跳过去。有待处理信号时，改走 `berberis_entry_ExitGeneratedCode`。

热路径约 25 条指令，不经过 C++ 查表、setjmp、thread_local 恢复指针，也不切换 FP 模式。

为什么可以省掉这些：

- **FCSR**：`leafscan.sh` 检查过主机 libc 里的这 8 个函数（`leafscan.txt`），都没有 FP 或 FCSR 指令，不碰 `$sp`，不用被调用者保存的寄存器，也不调用别的函数。所以 guest 舍入模式和待结算的 Flags 留在 FCSR 里，效果等同于两个区域之间的跳转，也不需要 Reconcile。
- **信号**：调用期间线程处于生成代码之外，异步信号照旧进入待处理队列，返回时检查。这和原来的入口一样。
- **空指针故障**：语义和 `RecoverHostCallFault` 相同，放弃这次调用，x0 保持原值，从 LR 继续。
  - `HandleHostSignal` 在 `AttachCurrentThread` 之后调用 `RecoverLeafHostCallFault`。
  - 条件是：上下文里的 `$sp` 等于 `leaf_host_call_sp`，`$s8` 等于本线程的 ThreadState。叶函数从不改这两个寄存器，所以条件成立只能是叶函数内部的故障，不会是处理程序之类其他代码的故障。
  - 恢复点 `berberis_entry_LeafHostCallFault` 经 C++ 循环回到 LR，同时恢复被调用者保存的寄存器。
- **函数指针**：存在 `berberis_leaf_host_functions` 里，静态初始化，装载时就已重定位好。

和原路径有一处不同：生成的 arm64 libc 表（`trampolines_arm64_to_*-inl.h`）把 memcmp 的长度声明成 `int32_t`，标准 trampoline 会对 w2 做符号扩展；叶入口传完整的 x2，也就是 guest 的 size_t。两者在 2 GiB 以下一致，超过时叶入口才是对的。

目前代理 libc 只转发 memcpy、memset、memcmp、strlen 四个，其余四个是 guest 代码，它们的入口暂时用不到。

## 结果（`r2/`，最终库 `d045221e`）

insnmix，perf stat，3 次重复，两种规模相减后只剩内核部分（`r2/perf-stat.txt`）：

| 用例 | 开关 | 周期/迭代 | 指令/迭代 | IPC |
|---|---|---:|---:|---:|
| libc_memcpy | 关 | 209.4 | 497.3 | 2.37 |
| libc_memcpy | 开 | **38.6** | **208.4** | **5.40** |
| libm | 关 | 327.8 | 1127.0 | 3.44 |
| libm | 开 | 323.7 | 1125.0 | 3.48 |

- libc_memcpy 快了 5.4 倍，相对原生（22.2 周期）从 9.4 倍降到 1.74 倍。
- 内核总周期：call 3.331G → 3.286G，int_alu 2.750G → 2.724G，都在噪声以内。
- 调用前后的开销没了以后，主机 memcpy 本身也不再显得比原生慢（IPC 5.4）。之前它在翻译进程里慢 4–5 倍，原因没有单独查明。

第一轮（`r1/`，库 `2d880114`，只是行号不同）：38.9 / 39.5 周期，结论相同。

## 测试

- **设备测试** `LeafHostCallTest` / `LeafHostCallRecoveryTest`，加上原有的 `HostBridgeBoundaryTest`，共 16 项，全部通过（`r*/targeted.txt`）：
  - 8 个函数各走一遍叶入口和 C++ 原路径（memcmp 用代理表里的真实签名），比较 x0..x30、v、FPSR 和内存。
  - 返回时直接分发到 LR 的区域；有待处理信号时退出，并且信号仍在队列里。
  - strlen(NULL) 和 memcpy(dst, NULL)：x0 保持原值，从 LR 继续，处理程序的信号掩码不泄漏。
  - 恢复条件里 `$sp`/`$s8` 的判断。
- **完整设备套件**：开关打开时 4492 项全过。默认模式下只有已知的不稳定测试 `CallInliningTest.CallerFollowsRewrittenCallee` 失败。它和本开关无关，是后台 gear-up 的时序问题，见 `../deploy-20261128b/`。
- **guest 程序 `leafprobe`**（`probe.sh`）：开关关、开时输出完全相同（`r2/probe-*.txt`）。
  - c：248,832 次调用，覆盖各种长度、对齐和重叠，与逐字节参考实现对比，0 错误。
  - n：空指针探测。strlen=0，memcpy 返回 dst，memset 返回 NULL，memcmp=0。程序装有 guest SIGSEGV 处理程序，这样 Berberis 才会安装主机处理程序（应用里 ART 总会装一个）；这个处理程序始终没有被调到。
  - sl：50 µs 定时信号下 1,244,160 次调用，约 2 万次信号，0 错误。信号处理程序里也调用 memcpy/strlen。

## 文件

- `leafscan.sh`、`leafscan.txt`：主机 libc 里 8 个叶函数的检查。
- `leafprobe.c`、`probe.sh`：guest 端到端程序。
- `leaf-round.sh`：一轮测试，包括定向测试、两种模式的套件、probe 和 perf stat。`wait-idle.sh` 等设备空闲 10 分钟后再启动它。
- `libcost/`：起因分析，包括剖析（`prof.sh`、`libsplit.py`、`libwhere.py`）和 perf stat（`libstat.sh`）。
- `r1/`、`r2/`：两轮结果。

## 后续

- 部署时持久化 `berberis.leaf_host_calls=1`。
- GL、Vulkan 等其他代理库仍走 C++ 原路径。可以考虑在调用通用入口前，跳过不需要的 FP 结算和表查询。
- 做法 B：在翻译代码里直接调用叶函数，省掉区域的出口和入口。现在一次调用约 16 周期，大头在 PLT、分发和写回读回。
