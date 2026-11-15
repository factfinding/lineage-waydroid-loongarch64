# FPSR 标志延迟到真正需要时才合并（2026-11-15）

接着 `tests/fpenv-20261114/` 做。chained_fp_mode 之后，懒惰区域每次退出仍要读一次 FCSR，把 Flags OR 进客户机 FPSR。那里的实验上限显示，连这一步也去掉还能再快约 3%（0.882 对 0.913）。原始数据在工作区 `logs/fpsr-defer-20261115/`。

## 1. 改动

### Berberis `aac8965b`：开关 `berberis.deferred_fpsr_flags`

代码里默认关闭，参与缓存键；要求 chained_fp_mode、native_fp、lazy_fpsr、fp_special_fallback 同时打开。

不变式：在生成代码里，宿主 FCSR 的 Flags 就是还没并进 FPSR 归宿的客户机异常位。和已经在归宿里的位重复不要紧，因为合并是 OR。FPCR 带 FZ/DN/FIZ/AH/NEP 时，Flags 不算客户机状态。

各处的处理：

| 位置 | 处理 |
|---|---|
| 懒惰区域出口 | 不再合并 |
| 统一后端里把 FPSR 当数据读、或写 FPCR 的区域 | 入口合并一次（特殊 FPCR 下丢弃），并清零 |
| 任何区域里的 MSR FPSR | 清零 Flags（写入的值取代了之前的位） |
| Lite 的 MRS FPSR、MSR FPCR | 合并（或丢弃）并清零 |
| Lite 的 MSR FPSR | 清零 |
| 所有进入 C++ 的跳板 | 恢复宿主模式之前合并（或丢弃）并清零 |
| 从 C++ 进入生成代码的跳板 | 清掉 C++ 留下的 Flags |
| 非懒惰区域改 FCSR 模式时 | 保留 Flags |

信号不用另外处理：生成代码里的故障经恢复代码和正常出口离开，sigreturn 会从 ucontext 恢复 FCSR。

### 顺带修复，不受开关控制

lazy_fpsr 打开时，出口合并后 Flags 仍留在 FCSR 里。非懒惰区域或 Lite 里的 MSR FPSR（例如 `feclearexcept`）不清 Flags，于是下一个懒惰区域出口又把已经清掉的位并了回去。现在只要 lazy_fpsr 打开，每个 MSR FPSR 都会清 Flags，Lite 的 MSR FPCR 也会清。

### Berberis `0a3958ec`：去掉多余的 FCSR 保存

第一版在非懒惰区域调用精确叶函数前后保存、恢复 FCSR。这次恢复写 FCSR 会让 FP 流水线串行化，scalar 构建里热循环每次都调叶函数，见第 3 节。

这个保存是多余的：叶函数只在舍入模式和 FCSR 不一致时才改写 FCSR，而在 chained 模式下，这只会发生在同一区域里出现过 MSR FPCR 之后。这样的区域入口已经合并过一次，MSR 又把后来的位清掉了，那些位也早已进了 FPSR 的 SSA 值。

## 2. 正确性

新增测试：

- `NativeFpTest.DeferredFpsrFlagsMatchExactPath`：6 个序列 × 20000 个样本，覆盖 7 种入口 FPCR（含 FZ、DN、AH）、区域内的 MSR/MRS FPSR 和 MSR FPCR。结果、MRS 读到的值、FPSR、FPCR 都和精确路径一致，回到 C++ 时宿主 Flags 为空。
- `NativeFpTest.DeferredFpsrFlagsIgnoreFlagsLeftByCpp`：C++ 留下的 Flags 不会进入客户机 FPSR。
- `FpsrFlagsTest.SurviveRegionTransitions`：经真实分发器执行，各块用 `br xN` 相连，每块单独成一个区域。内容依次是：产生 IXC → 读 FPSR → `msr fpsr, xzr` → 精确运算 → 读 FPSR → 除零 → 在特殊 FPCR 下运算 → 读 FPSR → 产生 IXC 后离开。只在所有块都到了优化层时断言（每组 1967 轮）。

用对照版本（去掉第 1 节的"顺带修复"，其余相同）跑同一个端到端测试，生产开关下在第 1033 轮读到 `x1 = 0x10`：`msr fpsr, xzr` 之后旧的 IXC 又回来了。修复后，三种配置（默认、钉住 17 个生产开关、再加本开关）都通过。

默认环境下完整套件无失败。

**发现**（未修复）：

- 生产开关下，所有块都还在 Lite 基础层的那 1000 轮里，有 999 轮 FPSR 不对：异常留在宿主 Flags 里，要等后面某个统一后端懒惰区域出口才合并。打开本开关后为 0/1000，因为 MRS 和跳板会合并。
- LoongArch 上的解释器对普通浮点运算完全不累计 FPSR 异常位（只有 x86 有 MXCSR 镜像）。

## 3. 性能（完整档，14 个负载 × 3 轮，相对同一个库关闭开关）

第一轮（库 `1bb5c36f`，`defer-*-summary.txt`）：contract 0.974、vector 0.977，scalar 却是 1.015：sor 1.25、lu 1.18、fft 1.13，指令数不变，周期多 18%。暂停 AOT worker 后复测（`defer2-scalar-summary.txt`），结果完全复现，原因就是第 1 节说的叶函数 FCSR 写入。

修正后（库 `40c00141`，`tests/inline-20261115/` 中的 `il0` 对 `ilbase`，AOT 暂停）：

| 构建 | 几何平均 | 最差的单项 |
|---|---:|---:|
| contract | **0.973** | 1.012（lu） |
| vector | **0.971** | 1.003 |
| scalar | **0.970** | 1.006 |

主要内核：Reductions-flt 0.84～0.85，fft 0.93～0.94，Reductions-dbl 0.94～0.96，montecarlo 0.93～0.97，bullet-ragdolls 0.96～0.97。

## 4. 过程中遇到的问题

- 用户的 Geekbench 结果页一直在前台，所以这几轮没有运行 `quiet.sh`（它会强制停止所有第三方应用），只在开始和结束时记录 `mLastUserActivityTime`。
- 系统 AOT 开机 4 小时后仍在满载重建。worker 跑在基准线程的 SMT 兄弟线程上时，会造成 20% 以上的噪声，所以后面几轮都先用 SIGSTOP 暂停 broker 和 worker，结束后 SIGCONT。
- `set -u` 和 `build/envsetup.sh` 冲突，导致一次构建没有执行。构建脚本里不能用 `set -u`。
- 端到端测试最初最后一块用的是 `fmul s11, s1, s2`，即 1.0 × 1e-8，结果精确、本来就不产生 IXC，后改为 `fadd`。
