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

热点分析用 `p14-hot.py` 和 `hot_analyze.py`：perf 采样，同时转储 JIT 区域（perf map）和 AOT 代码（产物映射），用 llvm-objdump-20 输出带每条指令样本数的反汇编。

## 结果（fa、fj-home、fa-home 都相对 fj，三套构建各 3 轮）

| 轮次 | 库 | contract | vector | scalar |
|---|---|---:|---:|---:|
| 基线 fa | `6233c3b1` | 1.065 | 1.039 | 1.042 |
| FDE 截断后 fa | `028db14e` | 1.045 | 1.041 | 1.044 |
| home_values：fj-home | `4d8e3f24` | 0.988 | 0.981 | 0.994 |
| home_values：fa-home | `4d8e3f24` | 1.017 | 1.009 | 1.019 |

各轮汇总在 `baseline-*-summary.txt`、`fde-*-summary.txt`、`home-*-summary.txt`。

## 找到的原因

1. **函数窗口吞掉了 PLT。** 窗口原来从 `.eh_frame_hdr` 里的函数起点一直延伸到下一个起点。scimark 中 `RandomMatrix` 的窗口包含了后面的 PLT，每次调用库函数都要进出这个单元，导入并写回整个单元的客户寄存器：每次 22 个通用寄存器、8 个向量寄存器，PLT 上花的时间是 JIT 的 3.5 倍。修复：窗口截断到 FDE 的 `pc_range`（Berberis `db2650f0`）。
2. **大单元的状态同步。** 单元把只是路过的寄存器（LR、callee-saved）放在宿主寄存器里，每个入口都全部导入、每个出口都全部写回；被溢出的这类值还会先从家位置读出再存到栈上。修复：`berberis.home_values`（Berberis `6c5e3bd4`）。家相等的值被溢出时就留在家位置，出口、边和恢复记录都不再写回。这对 JIT 热区域同样有效。
3. **还没解决：** sparse（fa-home 1.10–1.15）。x30 在整个函数里只在 `RET` 用一次，却一直占着一个寄存器，导致循环里的溢出更多。下一步让分配器优先溢出家相等的值。fft（1.09–1.12）和 bullet（1.03–1.09）还要再分析。
