# 翻译层性能差距测量报告（2026-11-10）

测量对象：已安装的 native88d（`libberberis_arm64.so` SHA256 `05158b9c…`），3A6000，CPU 0 单线程。
测量期间停用了 `berberis_aot` 服务并关闭了第三方应用，测完后已恢复 `berberis_aot`；第三方应用没有重新启动。
没有替换系统库，也没有改动系统属性、应用数据或缓存。原始数据在 `logs/translation-gap-20261110/`。

## 1. 三方对照（14 个开源负载 × 向量/标量两种编译 × 3 轮，252 次运行全部通过结果校验）

“慢几倍”指相对 LA64 原生，取预热后的中位数。区域上限用运行时默认值 128。

- 统一后端（native88d）和旧 Lite 后端相比：向量组中 4 个负载更快、10 个更慢；标量组中 7 个更快、7 个更慢。
  最差的是 Monte Carlo：旧 Lite 慢 7.9–10.3 倍，统一后端慢 25.6–25.7 倍。
- 统一后端执行的指令数是原生的 7–20 倍，在每个负载上都比旧 Lite 多（1.3–2.7 倍）；它的 IPC 为 2.5–3.9，接近原生。
- 旧 Lite 的指令数是原生的 4–9 倍，但在访存密集的负载上 IPC 只有 0.7–1.3。

结论：重构让访存密集型负载变快了（寄存器分配减少了状态访存），但让浮点和调用密集型负载变慢了（生成的指令更多，见第 2 节）。
这和 Geekbench 略降的现象一致。

## 2. 开销归因（诊断版库，BERBERIS_COST_MAP=1，采样只取稳态窗口）

采样时的耗时与正式基准相差不到 2%。统一后端的样本分布：

| 负载 | 主体 | 浮点精确慢路径 | 控制流/出口 | 入口 |
|---|---:|---:|---:|---:|
| 归约 float | 33% | 57% | 8% | 1% |
| Monte Carlo | 38% | 32% | 27% | 2% |
| Bullet ragdolls | 62% | 23% | 5% | 4% |
| LU | 71% | 22% | 6% | 1% |
| FFT | 77% | 20% | 3% | 1% |
| LZMA | 65% | 0% | 26% | 2% |

翻译运行库、宿主库和内核合计都不到 8%。旧 Lite 中“状态访问和寄存器搬运”占 10–33%。

指令级分析（运行中途从内存转储热区域的代码并反汇编）：

- **FCSR 写入是最大的单项开销**。在已标注的热区域里，紧跟在 `movgr2fcsr` 后面的指令吸收了 Monte Carlo 68%、归约 float 35% 的样本。
  原生微基准实测：每次 `movgr2fcsr` 约 8.8 ns（约 22 个周期），不管写入的值是否变化（`fcsr-cost.txt`）。
- **实现错误一**：区域出口用完整的 FCSR 值和入口时保存的值比较，以此决定是否需要恢复。浮点运算会改动累计标志位，
  所以两者几乎总是不相等，于是每个浮点区域的每次出口都写一次 FCSR。入口处的同类比较用了掩码 `0x31f`，出口处漏掉了。
  宿主和客户机都是 RN 模式时，这次写入不改变任何东西。
- 精确慢路径每次调用都会重设 FCSR。`FCMP` 没有快路径（主体里是一条无条件跳转），
  归约 float 的最热循环（`if (a[i] > max)`）每次迭代都会进入慢路径。
- `ScalarMinMaxFast` 把 ±0 输入送进慢路径，所以 `fmaxf(x, 0)` 每次都走慢路径。调用微基准中 `guest_fmax_call`
  在统一后端下比原生慢 27.9 倍，在旧 Lite 下是 8.7 倍。

## 3. 浮点语义实测（`fp-probe/`）

默认 FCSR 下，LA 硬件在以下方面与 ARM 逐位一致：NaN 传播（qNaN/sNaN 优先级、静默化、载荷保留）、默认 NaN 的值、
FMA 中 NaN 的优先顺序、`fmax`/`fmin` 对 ±0 和 NaN 的处理（与 FMAXNM/FMINNM 相同）、`ftintrz` 的饱和规则、
次正规数运算，以及 LSX 向量版。目前只发现一处差异：FMA 中乘积为 0×∞、加数为 qNaN 时。
统一后端现有的大部分输入守卫和精确慢路径，防的是这块硬件上并不存在的差异。
（这是抽样结论，采用前需要做大规模随机差分测试。）

## 4. 调用开销（`callbench/`，3 次取中位数，单位 ns/次）

| 用例 | 原生 | 旧 Lite | 统一后端 |
|---|---:|---:|---:|
| 客户机内叶函数调用 | 1.6 | 5.9 | 6.6 |
| 客户机内嵌套调用 | 3.6 | 16.0 | 16.1 |
| `fmaxf` 叶函数调用 | 2.8 | 24.3 | 77.8 |
| 宿主 `memcpy`（16 字节） | 3.4 | 374 | 376 |
| 宿主 `strlen` | 7.6 | 389 | 390 |
| 宿主 `clock_gettime` | 11.6 | 374 | 379 |

- 每次宿主调用约 375 ns，其中：掩码查询系统调用约 157 ns，`RunHostCallFromGuest` 的其余部分约 50 ns，
  其余约 170 ns 是从生成代码退出到运行库、再派发回生成代码的往返（按以前的开销拆分数据推算）。
- **实现错误二**：“内存函数免查掩码”的优化只在 `pc == ToGuestAddr(arg)` 时生效。
  应用通过客户机 libc 的 proxy 桩调用 `memcpy`/`strlen` 时，这个条件不成立，所以每次调用仍然查询掩码
  （`rt_sigprocmask` 次数与调用次数一一对应）。这个优化在真实应用里从不生效。
- 换算到原神：11 月 3 日剖析中，图形线程每秒约 42 万次 `rt_sigprocmask`。
  按每次宿主调用 375 ns 估算，宿主调用边界约占该线程 16%，其中系统调用约 7%。这是估算，不是实测份额。

## 5. 回答“设计、实现，还是到了上限”

- **没有到上限。** 在 IPC 已经接近原生的情况下，统一后端执行的指令数仍是原生的 7–20 倍；
  浮点语义的硬件差异实测极小；ARM64 和 LA64 的结构非常接近。
- **实现层面**：有两个实现错误，修复成本很低，而且对所有应用都有效——FCSR 出口比较没加掩码、免查掩码优化永远不生效。
  第一个错误很可能是统一后端在浮点代码上比旧 Lite 更慢的主要原因之一。
- **设计层面**：剩下的差距主要来自三个设计选择：浮点“默认精确，快路径是例外”；
  宿主调用要经过运行库往返并查询掩码；区域边界（调用、返回、出口）上要写回状态并派发。
- AOT 只节省编译和预热时间，不改变稳态代码质量。所以原神这类长时间稳态运行的负载，帧数没有变化是预期结果。

## 6. 建议顺序（全部面向所有应用，每项都有独立开关）

1. 修复 FCSR 出口比较（只比较使能位和舍入模式；客户机舍入模式与宿主相同时完全跳过写入）；
   并尽量减少慢路径里的 FCSR 重设。
2. 修复免查掩码优化：按宿主函数指针判断，而不是比较 `pc` 和 `arg`。
3. 浮点原生化：FCMP（与后续条件跳转融合）、min/max 的 0 输入、FABS/FNEG/FDIV/FSQRT/FCVT 等，
   详见 `FP_POLICY_DESIGN.zh-CN.md`。前提是先完成随机差分测试。
4. 宿主调用掩码缓存（`HOST_CALL_MASK_DESIGN.zh-CN.md`），然后为每个函数单独生成跳板，
   去掉“退出到运行库再派发回来”的往返。
5. 改造状态模型和调用/返回边界（固定寄存器映射、直接跳转链接、利用硬件返回地址预测）。
6. 后台 AOT 调度降级（测量期间它占满约一个核）。

每一项都用本次的三方对照、调用微基准和开销归因重新测量，与本报告的数据对比。

## 7. 本次产出

- `scripts/run-native-translation-bench.py`：支持多个后端变体交替运行、`--max-region-insns`、`--perf-stat`。
- `scripts/attribute-berberis-costs.py`、`tests/translation-gap-20261110/profile-costs.sh`、`dump-hot-code.py`、`annotate-hot-code.py`。
- `berberis-cost-map-diagnostics.patch`：诊断开关补丁，已从源码树撤下；`out/` 已重新编译回 native88d（哈希一致）。
- 设备上保留的文件：容器内 `/data/local/tmp/tg-costmap/`、基准目录 `/data/local/tmp/native-translation-bench-*`；
  宿主机上 `/root/tg-profile/`、`/root/tg-dump/`、`/root/native-translation-bench-perf/`。

## 8. 追加（2026-11-10 晚）：修复一、二的候选库与浮点差分测试

候选库 `aa038af1…`（补丁见 `logs/translation-gap-20261110/fix1-candidate/fix1.patch`），未部署，只通过 `LD_LIBRARY_PATH` 私有加载。

- 修改：统一后端的区域出口、统一后端慢路径入口、Lite 的 `EmitCloseFpEnvironment` 三处，只在舍入模式或使能位（`0x31f`）不同时才写 FCSR；
  proxy 方式注册的 `memcpy`/`memmove`/`memset`/`memcmp`/`strlen`/`strnlen`/`strcmp`/`strncmp` 跳过掩码查询。
- 宿主 FCSR 契约改为：舍入模式和使能位逐位恢复，原有标志位不会被清除，客户机运算可以增加标志位、留下 Cause。
  新增 `runtime/arm64/host_fcsr_contract.h`，7 处旧的全等断言改用它；第一轮的 1202 次断言失败全部满足新契约。
- 完整套件：4382 个测试，4359 通过、23 跳过、0 失败（新增 `ProxiedMemoryLeafMatchesDirectLeafSemantics`）。
- 三方对照（252 次运行，0 失败）：修复后相对 native88d 的几何平均耗时，向量组 0.835、标量组 0.834。
  归约 0.55–0.59，Monte Carlo 0.58–0.59，FFT/LU/Bullet 0.81–0.85，整数负载 0.98–1.01。指令数不变，IPC 上升。
  native88d 当天的复测与上午相差 ±1.6% 以内。
- 调用微基准：`rt_sigprocmask` 从每次运行 660 万次降到 220 万次（只剩 `clock_gettime`）；
  `memcpy` 352→100 ns，`strlen` 358→104 ns，`fmaxf` 叶函数调用 77.6→49.0 ns。

浮点差分测试（`fp-diff/`，ARM 一侧用 `qemu-aarch64 -cpu max` 作为参考，LA 一侧原生执行打算采用的指令序列）：
41 个操作码，每个 3 个种子 × 262144 组输入，特殊值占比较高。所有不一致都属于三类已知差异：
非 NM 版 FMAX/FMIN 遇到 NaN；FMA 的 0×∞ + qNaN；只差 UFC（舍入前判定下溢）。其余操作码（包括 FCMP/FCMPE 的 NZCV 拼接、
FCVTZU 的截断夹取，以及向量 4S/2D 的 add/mul/maxnm/minnm）结果和标志位全部逐位一致。

第 6 项（AOT 节流）：Waydroid 中没有 cpuset，`ServiceCapacityLow` 不起作用。worker 可以直接改用 `SCHED_IDLE`
（现有策略允许 `setsched`）；按负载暂停需要改 sepolicy（读 `/proc/stat`），并通过 broker 到 worker 的管道协作完成，暂缓实现。

## 9. 追加：浮点原生化第一批（Berberis eae5c788，`BERBERIS_NATIVE_FP=1`）

- 正确性：NativeFpTest 与精确路径对比，51 种指令形式 × 8 种 FPCR × 2048 组输入（83.6 万次执行），
  寄存器、NZCV 和其余状态逐位一致；FPSR 仅 38 次只差 UFC；FZ/DN/AH 下的回退完全一致。完整套件 4384 个，0 失败。
- 三方对照（相对只含修复一、二的版本）：几何平均耗时 0.851（向量组）/ 0.904（标量组），没有任何负载变慢；
  相对最初的 native88d 为 0.712 / 0.756。指令数大幅下降（例如普通循环 double 从原生的 10.8 倍降到 5.3 倍），
  IPC 降到 2 左右：每个浮点操作后为计算 FPSR 而读 FCSR，造成串行依赖。这是下一步“FPSR 懒惰计算”要解决的。
- 设计文档：`FP_POLICY_DESIGN.zh-CN.md`（浮点）、`HOST_CALL_MASK_DESIGN.zh-CN.md`（宿主调用）、
  `STATIC_REGISTER_MAPPING_DESIGN.zh-CN.md`（静态寄存器映射）。
