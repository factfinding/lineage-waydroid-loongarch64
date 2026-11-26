# 调用内核过渡开销的原生仿写消融（2026-11-25）

目的：insnmix `call` 内核在 JIT 热区下约 12.6–16.5 周期/次循环，原生 LA64 约 3.1。
常驻寄存器两组（`tests/resident-20261124/`）与前向出口免轮询都无效，PMU 只显示
IPC≈5.4、分支和 icache 缺失可忽略。这里把 `tests/insnmix-20261124/hot-call/` 中
三个区域（调用点、叶函数、返回点）的翻译代码用 LA64 汇编原样仿写，逐个去掉因素，
直接量每次循环的周期数。

文件：

- `transition_replica.S`：宏 `REPLICA name, slot, poll, state, frame, lbt, gmem`。
  - `slot` 1 为现状：4 条指令物化槽地址、`ld`、`jr`，RET 走两级表。2 为从已知基址寄存器单次 `ld` 后 `jr`。3 为 `jr` 到已持有目标的寄存器。0 为直接 `b`。
  - `gmem` 1 为现状：每次 guest 栈访问各做一次 `bstrpick` 清理地址。2 为清理一次、偏移并入 `ld` 立即数。
- `replica_main.c`：`replica VARIANT ITERATIONS`。
- `build.sh`：在 home-x64 上构建到 `logs/transition-replica/replica`。
- `run-replica.sh`：设备 root 上运行，绑 CPU 2，`perf stat` 3 次取中位数，N=3 亿，`VARIANTS=` 可选。
- `run2.txt`（全部 16 个变体）、`run3.txt`（地址折叠与组合）。

结果（周期/次循环，设备空闲，launcher3 前台）：

| 变体 | 周期 | 指令 | 相对 base |
|---|---:|---:|---:|
| base（现状） | 16.25 | 87.4 | — |
| noslot（直接 `b`） | 12.38 | 63.4 | -3.9 |
| slotload（单次 `ld`+`jr`） | 13.03 | 66.4 | -3.2 |
| slotreg（`jr` 寄存器） | 12.55 | 63.4 | -3.7 |
| nogmem | 12.95 | 76.4 | -3.3 |
| foldgmem | 14.66 | 81.4 | -1.6 |
| nostate | 14.40 | 72.4 | -1.9 |
| nolbt | 14.89 | 80.4 | -1.4 |
| noframe | 15.39 | 83.4 | -0.9 |
| nopoll | 15.91 | 75.4 | -0.3 |
| slotload_foldgmem | 11.76 | 60.4 | -4.5（-28%） |
| min（全部去掉） | 5.19 | 15.3 | -11.1 |

结论：

- 没有单一主导因素。base 的 IPC 为 5.4，接近核心宽度，周期大致随指令数线性变化。
- 分派开销主要来自槽地址的 4 条指令常量物化和 RET 的两级查表依赖链，而不是间接跳转本身：slotreg 与 noslot 只差 0.2 周期，`jr` 预测正确时几乎免费。
- guest 地址清理一次加偏移折叠，可以拿回 guest 栈访问开销的一半。
- 两者组合省 28%。
- 仿写去掉 state 省 1.9 周期，但真实的常驻寄存器实现无收益。原因是真实实现还多了寄存器搬移，可分配寄存器也从 21 个降到 12–13 个，抵消了收益。

## 更正与补充（run4，2026-11-25 晚）

对照真实热代码（`tests/insnmix-20261124/hot-call/hot-0.txt`）发现两点：

- 返回点区域的热路径在 `bne` 之后跳到 0xd0。路径上只写回 x20 和标志位，然后从槽位退出。从 guest 栈恢复 x19/x20/x29/x30 那段是函数尾声，是冷路径。
- 所以 `gmem` 因素（-3.3 周期）和"guest 地址折叠省一半"两条结论，对调用内核不成立。

`hot_*` 变体按真实热路径仿写，即 `gmem=0`。新增两个 `slot` 取值：4 表示指令数相同、但地址由互不依赖的指令拼出；5 表示字面量池。

| 变体 | 周期 | 指令 |
|---|---:|---:|
| hot（现状） | 12.90 | 76.4 |
| hot_indep（指令数不变，依赖链从 5 级降到 2 级） | 12.87 | 76.4 |
| hot_literal（`pcalau12i` + `ld` + `ld` + `jr`） | 12.21 | 70.4 |
| hot_slotload（单次 `ld`，RET 也只加载一次） | 10.21 | 55.4 |
| hot_noslot（直接 `b`） | 10.20 | 52.4 |
| hot_slotreg（`jr` 到寄存器） | 9.38 | 52.4 |

结论：耗时只跟指令数有关，跟依赖链深度无关，IPC 约 5.9。这个结论被用于 `berberis.short_dispatch`，见 `tests/short-dispatch-20261125/`。
