# 第二档 P1.4：函数级优化（2026-11-21 起）

验收标准（计划 §8.3）：函数级单元比热重编快多少。

## 验收方法

所用文件：`p14-broker.py`、`p14-bench.sh`，以及 `scripts/run-native-translation-bench.py` 新增的 `--remote-directory` 和 `--extra-variants`。

- 内核基准程序（三套构建，27 个 ARM64 程序）推到容器里的 `/data/app/p14-bench/<构建>`。
- 每种配置在容器里起一个测试 AOT broker，用候选库，有独立的存储和 socket（`/data/local/tmp/p14-aot-<标签>`），清单里只有这些程序，全量编成 v2 函数级单元。已部署的 broker 不受影响。
- 每种配置对应两个变体：
  - `fj`：JIT 热重编，socket 指向不存在的路径；
  - `fa`：从测试 broker 取 AOT。AOT 代码不会再升档，所以测到的是函数级单元的稳态性能。
- 两个变体的代码生成开关完全相同：生产开关、后台升档、数据驱动恢复。正式跑之前，先用 `BERBERIS_AOT_DIAGNOSTICS=1` 确认 `fa` 确实命中了 AOT。
- `home-round.sh`、`residency-round.sh` 先在容器里跑完整的设备测试（默认和打开新开关的几种组合），全部通过才跑基准。

热点分析用 `p14-hot.py` 和 `hot_analyze.py`：perf 采样，同时转储 JIT 区域（perf map）和 AOT 代码（产物映射），用 llvm-objdump-20 输出带每条指令样本数的反汇编。

## 结果（都相对 fj，三套构建各 3 轮）

`-home` 表示打开 `berberis.home_values`，`-hr` 表示同时打开 `berberis.home_values` 和 `berberis.home_residency`。

| 轮次 | 库 | contract | vector | scalar |
|---|---|---:|---:|---:|
| 基线 fa | `6233c3b1` | 1.065 | 1.039 | 1.042 |
| FDE 截断后 fa | `028db14e` | 1.045 | 1.041 | 1.044 |
| home_values：fj-home | `4d8e3f24` | 0.988 | 0.981 | 0.994 |
| home_values：fa-home | `4d8e3f24` | 1.017 | 1.009 | 1.019 |
| 溢出顺序：fj-home | `470605a7` | 0.986 | 0.983 | 0.991 |
| 溢出顺序：fa-home | `470605a7` | 1.009 | 1.007 | 1.019 |
| home_residency：fj-hr | `03cb5ac6` | 0.970 | 0.978 | 0.980 |
| home_residency：fa-hr | `03cb5ac6` | 0.981 | 0.984 | 0.997 |
| call_return_frequency：fj-hrc | `0393837a` | 0.975 | 0.974 | 0.981 |
| call_return_frequency：fa-hrc | `0393837a` | 0.981 | 0.977 | 0.998 |

同一轮里，`03cb5ac6` 的 fj-home 为 0.982 / 0.984 / 0.992，fa-home 为 1.008 / 1.008 / 1.019；`0393837a` 的 fa-hr 为 0.985 / 0.982 / 1.000。`-hrc` 在 `-hr` 之上再打开 `berberis.call_return_frequency`。

27 个程序的 v2 产物总大小：base 112.9 MB，home 107.9 MB，hr 99.5 MB，hrc 99.1 MB。

各轮汇总在 `baseline-*-summary.txt`、`fde-*-summary.txt`、`home-*-summary.txt`、`home-order-*-summary.txt`、`residency-*-summary.txt`、`callret1-*-summary.txt`（第一版，库 `10bcc563`，另有只开 home_values 和新开关的 hc）、`callret-*-summary.txt`（提交的版本）。

整次运行的按函数剖析：`p14-prof.py`（设备上，从进程启动采样到退出，适合 TSVC 这类按函数依次运行的程序）和 `p14-funcs.py`（开发机上，把样本按客户函数归到 AOT 单元、JIT 区域或运行时，并列对比几个变体；`--dump 函数名` 输出带样本数的反汇编）。`prof-round.sh` 是 ControlLoops 和 sparse 的剖析轮次。

## 找到的原因

1. **函数窗口吞掉了 PLT。** 窗口原来从 `.eh_frame_hdr` 里的函数起点一直延伸到下一个起点。scimark 中 `RandomMatrix` 的窗口包含了后面的 PLT，每次调用库函数都要进出这个单元，导入并写回整个单元的客户寄存器：每次 22 个通用寄存器、8 个向量寄存器，PLT 上花的时间是 JIT 的 3.5 倍。修复：窗口截断到 FDE 的 `pc_range`（Berberis `db2650f0`）。
2. **大单元的状态同步。** 单元把只是路过的寄存器（LR、callee-saved）放在宿主寄存器里，每个入口都全部导入、每个出口都全部写回；被溢出的这类值还会先从家位置读出再存到栈上。修复：`berberis.home_values`（Berberis `6c5e3bd4`）。家相等的值被溢出时就留在家位置，出口、边和恢复记录都不再写回。这对 JIT 热区域同样有效。
3. **家相等的值抢寄存器。** sparse 的 x30 在整个函数里只在 `RET` 用一次，但它的参数链合并后按成员个数算权重，比循环里的值更重，循环因此溢出。修复（Berberis `467560b8`）：全部由同一槽家相等值组成的合并组按实际使用排溢出顺序，只有整组才回家位置。sparse 的 fa-home 从 1.15 降到 1.13。
4. **跨调用的值每次调用都进出一趟。** 函数级单元每次调用外部函数都离开生成代码。fft 的 main 在调用 FFT 的循环两边都要用几个 FP 值，每次调用前写回家位置，返回后再导入。修复：`berberis.home_residency`（Berberis `5db558b7`）。把每个通用或向量槽的转发参数（在本块没有计算用途）沿原样传递的边连成链；如果按块频率估计，链上的出口写回和入口导入多于进出链时的存取，整条链就留在家位置。fft 的 fa 从 1.08–1.13 降到 0.94–0.96。
5. **调用把外层循环"打断"了。** 调用离开单元，在返回地址这个入口回来，块频率估计只看单元内部的边，所以带调用的循环根本不算循环，里面的内循环也就和外层代码一样"热"。TSVC 的 vas 等函数里，residency 因此把内循环开头重新加载的 x11、v0 留在家位置，每次内循环回跳都要存一次。修复：`berberis.call_return_frequency`（Berberis `bfec0cf7`）。以调用结束的块额外连到返回地址处入口所在的块；发起调用的块本身仍按不加这条边时的深度算。第一版连调用块也算进循环，lzma 的 `Bt4_MatchFinder_Skip` 里只在缓冲区到头才调用的 `MatchFinder_CheckLimits` 被当成和循环一样热，内循环多了两次栈存储（+12%）。ControlLoops 的 fa 从 1.01–1.06 降到 1.00–1.03，指令数回到 1.00；lzma 0.966 → 0.935–0.952。只开这个开关、不开 residency 时没有差别。
6. **还没解决：**
   - sparse 的 fa 仍是 1.07–1.12，fj 没有这个差距。JIT 区域和 AOT 单元编的是同一个函数（单入口、块按地址排），但 AOT 每处理一行多出约 19 条寄存器间 move、几次写回家位置和一次栈存取（指令数 1.09）。已知的结构差别只有 AOT 单元包含末尾的 `RET` 块，还没验证。
   - vag、vif、va：fa-home 的内循环和 JIT 逐条相同，却慢 15–22%；循环和区域的起点都 64 字节对齐。bullet 也类似，AOT 指令数少 10–16%，时间却差不多。原因未知，怀疑代码布局。
   - fa-hrc 相对 fj-hrc 还慢 0.3–1.7%。
