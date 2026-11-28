# LBT 与 FP/LSX 传送指令的延迟和吞吐（3A6000，2026-11-28）

`lbt-bench.c` 在设备主机上原生运行，用 root 身份，绑在 CPU 2（`taskset -c 2`）。计数来自 perf_event 的用户态核心周期，每项取 7 次中的最小值。两次运行逐项一致，结果在 `lbt-bench.txt`。目的是核对非官方 LoongArch 指令手册的 LA664 数据（https://jia.je/unofficial-loongarch-intrinsics-guide/latency_throughput/ ，表里是 3C6000，同为 LA664 核），并比较比较跳转的几种写法。

| 指令 | 手册（延迟 / 每周期条数） | 实测 |
|---|---|---|
| `x86sub.d`、`armsub.w` | 3 / 0.5 | 接 `armmfflag` 的链每步 4（3 + 1）；两周期一条 |
| `armmfflag` | 1 / 1 | 每周期 1 条 |
| `setarmj` | — / 1 | 每周期 1 条；`x86sub.d`→`setarmj` 链每步 3 |
| `vinsgr2vr.d` | 3 / 1 | 和 `vpickve2gr.d` 往返 6；每周期 1 条 |
| `vextrins.d` | 1 / 4 | 1 / 4 |
| `vfadd.d`、`fadd.d` | 3 | 3 |
| `movgr2fr.d`→`movfr2gr.d` | — | 往返 4 |
| `ld.d` 指针追逐 | — | 3 |
| `sub.d` | — | 每周期 4 条 |

标量 FP 加载，每步都是：加载，再用 `vpickve2gr.d` 或 `movfr2gr.d` 取回地址：

| 写法 | 周期 |
|---|---:|
| `ld.d` → `vxor` + `vinsgr2vr.d`（现在） | 10 |
| `fld.d` → `vxor` + `vextrins.d` | 9 |
| `fld.d` → `vinsgr2vr.d $zero, 1` | 9（少一条指令） |

一次 guest 比较跳转（`subs; b.ne`，跳转不发生）在稳态循环里每次所需的周期：

| 写法 | 指令 | 周期 | 两个比较 |
|---|---:|---:|---:|
| 现在的序列 | 9 | 4.0 | 8.0 |
| NZCV 留在 eflags | 5 | 3.0 | 6.0 |
| LBT 运算 + 原生跳转 | 4 | 2.0 | 4.0 |
| 原生 | 2 | 1.0 | 1.0 |

周期数等于各条 LBT 指令占用之和：`x86sub` 2、`armmfflag` 1、`setarmj` 1。由此推断它们共用一个不流水的单元。设计结论见 `../../docs/BERBERIS_LAZY_FLAGS_DESIGN_20261128.zh-CN.md`。

构建：`gcc -O2 -o lbt-bench lbt-bench.c`（设备上的 GCC 16）。LBT 指令写成 `.word`，编码取自 `assembler/include/berberis/assembler/loongarch64.h`。
