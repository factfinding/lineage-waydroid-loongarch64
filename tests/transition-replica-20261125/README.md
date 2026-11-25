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
