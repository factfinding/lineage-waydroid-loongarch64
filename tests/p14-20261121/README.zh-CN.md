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

同一轮里，`03cb5ac6` 的 fj-home 为 0.982 / 0.984 / 0.992，fa-home 为 1.008 / 1.008 / 1.019。

27 个程序的 v2 产物总大小：base 112.9 MB，home 107.9 MB，hr 99.5 MB。

各轮汇总在 `baseline-*-summary.txt`、`fde-*-summary.txt`、`home-*-summary.txt`、`home-order-*-summary.txt`、`residency-*-summary.txt`。

## 找到的原因

1. **函数窗口吞掉了 PLT。** 窗口原来从 `.eh_frame_hdr` 里的函数起点一直延伸到下一个起点。scimark 中 `RandomMatrix` 的窗口包含了后面的 PLT，每次调用库函数都要进出这个单元，导入并写回整个单元的客户寄存器：每次 22 个通用寄存器、8 个向量寄存器，PLT 上花的时间是 JIT 的 3.5 倍。修复：窗口截断到 FDE 的 `pc_range`（Berberis `db2650f0`）。
2. **大单元的状态同步。** 单元把只是路过的寄存器（LR、callee-saved）放在宿主寄存器里，每个入口都全部导入、每个出口都全部写回；被溢出的这类值还会先从家位置读出再存到栈上。修复：`berberis.home_values`（Berberis `6c5e3bd4`）。家相等的值被溢出时就留在家位置，出口、边和恢复记录都不再写回。这对 JIT 热区域同样有效。
3. **家相等的值抢寄存器。** sparse 的 x30 在整个函数里只在 `RET` 用一次，但它的参数链合并后按成员个数算权重，比循环里的值更重，循环因此溢出。修复（Berberis `467560b8`）：全部由同一槽家相等值组成的合并组按实际使用排溢出顺序，只有整组才回家位置。sparse 的 fa-home 从 1.15 降到 1.13。
4. **跨调用的值每次调用都进出一趟。** 函数级单元每次调用外部函数都离开生成代码。fft 的 main 在调用 FFT 的循环两边都要用几个 FP 值，每次调用前写回家位置，返回后再导入。修复：`berberis.home_residency`（Berberis `5db558b7`）。把每个通用或向量槽的转发参数（在本块没有计算用途）沿原样传递的边连成链；如果按块频率估计，链上的出口写回和入口导入多于进出链时的存取，整条链就留在家位置。fft 的 fa 从 1.08–1.13 降到 0.94–0.96。
5. **还没解决：**
   - sparse 的 fa 仍是 1.07–1.11，fj 没有这个差距。
   - ControlLoops 的 fa-hr 是 1.01–1.07，比 fa-home 最多高 4%，contract 和 vector 的指令数也多约 3%；JIT 没有变化。需要看 residency 在这些单元里把哪些链留在了家位置。
   - fa-hr 相对 fj-hr 还慢 0.6–1.7%。
