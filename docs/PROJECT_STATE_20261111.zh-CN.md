# 开发交接：2026-11-11

本文档是当前的交接入口，取代 `PROJECT_STATE_20261109.zh-CN.md`（旧文档保留，作为历史记录）。
详细的测量数据、分析过程和每一步的结果，见 `tests/translation-gap-20261110/REPORT.zh-CN.md`（第 1–13 节）。

## 1. 从哪里继续

- 工作区：`/home/noctis/aosp-la64`。Android 树在 `lineage-waydroid-23.2`，集成仓库在 `lineage-waydroid-loongarch64`。
- 开始工作前先读工作区的 `AGENTS.md`；操作设备前完整读 `DEVICE.md`。
- 所有提交都只在本地，**没有推送**。

## 2. 设备当前状态（2026-11-11 21:50）

- 已部署的系统库：`dc1c1514262221f303d68bf410cb1e1de7605b26181e2998ca2a7f5aa927e06c`，包含 Berberis 截至 `98074a52` 的全部提交。
- 备份：
  - 部署前的版本（`8769234c…`，只含浮点原生化第一批）：`/var/lib/waydroid/deploy-backups/20261111-124042-fp-hostcall/`
  - 最初的 native88d（`05158b9c…`）：`/var/lib/waydroid/deploy-backups/20261110-213555-native-fp/`
  - 回滚按 DEVICE.md 的流程，使用确切的备份路径。
- 三个新开关已打开，但**是非持久的**（用 `setprop` 设置），宿主机或 Waydroid 重启后会失效。重新打开：

  ```bash
  ssh la64-root 'L="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
  $L /system/bin/setprop berberis.native_fp 1
  $L /system/bin/setprop berberis.lazy_fpsr 1
  $L /system/bin/setprop berberis.host_mask_cache 1'
  ```

  Berberis 在每个应用进程启动时读取这些属性，所以设置后要重新打开应用才生效。
  会话没有运行时，先按 DEVICE.md 以 `noctis` 身份启动 `waydroid session start`，等 `sys.boot_completed=1`。
- `berberis.unified_native=1` 本来就是持久的（写在 `waydroid.cfg` 和 `waydroid_base.prop` 里）。
- GPU 身份配置和 `VK_LAYER_LOCAL_genshin_copy_sync` 同步补偿没有改动，必须保留。

## 3. 本轮完成的工作（Berberis，分支 `loongarch64/lineage-23.2`）

| 提交 | 内容 | 开关 | 主要效果 |
|---|---|---|---|
| `e4c271ca` | 区域出口只在舍入模式或使能位不同时写 FCSR | 始终生效 | 14 个负载几何平均 0.835 |
| `63e590c6` | proxy 方式调用的 `memcpy`/`strlen` 等跳过信号掩码查询 | 始终生效 | `memcpy` 352→100 ns |
| `eae5c788` | 浮点运算原生化（加减乘除、开方、min/max、FMA、FABS/FNEG、FCMP） | `berberis.native_fp` | 再 0.85–0.90 |
| `210a7d55` | 宿主调用信号掩码缓存（代数计数器） | `berberis.host_mask_cache` | `clock_gettime` 368→137 ns |
| `50bbba2f` | FPSR 懒惰计算（区域出口才合并标志位） | `berberis.lazy_fpsr`（需要 `native_fp`） | 完整档再 0.61–0.62 |
| `9e1bd34a` | 标量转换原生化 | 随 `native_fp` | 完整档再 0.93–0.94 |
| `0010b01b` | FMSUB/FMLS/FNMADD/FNMSUB | 随 `native_fp` | 乘加合并版本：FFT 0.43、LU 0.29 |
| `bb40453d` | FCVTZU、SIMD 转换、成对运算、归约 | 随 `native_fp` | 快速档 0.98 |
| `98074a52` | 宿主调用故障恢复改用专用 setjmp，去掉栈变量清零 | 始终生效 | `memcpy` 95→78 ns |

效果一栏是耗时比，越小越快；“再”指相对上一行完成后的版本。

**累计**：原有基准集（`-ffp-contract=off` 编译）上，相对最初的 native88d，耗时降到 **0.42–0.44**（截至 `9e1bd34a` 的完整档）。
之后几个提交的数据来自快速档。

**正确性验证**：
- 每一版都跑了设备上的完整测试套件（最后一次 4387 个，4364 通过、23 个需显式开启的跳过、0 失败）。
- `NativeFpTest` 以精确路径为参考（精确路径已经过 QEMU oracle 验证），覆盖 104 种指令形式，即时和懒惰两种模式各 170 万次执行，
  外加多指令序列。结果、NZCV、整数寄存器逐位一致，FPSR 只允许差 UFC。
- 浮点差分测试 `tests/translation-gap-20261110/fp-diff/`（以 `qemu-aarch64 -cpu max` 为参考，41 个操作码，每个 78.6 万组输入）
  证明默认 FPCR 下 LA 硬件和 ARM 逐位一致，只有三类已知差异：FMA 的 0×∞+qNaN、非 NM 版 FMAX/FMIN 遇 NaN、FPSR.UFC。
- 27 个 ARM64 应用冒烟测试：26 个存活、加载新翻译库、没有新增崩溃；Clash Royale 是已有的保护 SDK 失败（错误码 02），
  三个开关关闭时完全相同。

**还没有验证的**：
- 最新版本 `dc1c1514` 上的**原神帧数和 Geekbench 分数**。原神 14.5 FPS 是在更早的 `8769234c` 上测的，而且不是受控的前后对比。
- 长时间运行的稳定性。
- 三个开关的持久化。

## 4. 下一步（建议顺序）

1. **应用层验证（需要用户操作）**
   - 原神：站在同一位置不动，用 `tests/backend-performance-20261103/light-device.py` 采样 30 秒。
     做 A/B：三个开关全开，对比全关（`setprop` 后重开游戏）。部署后的第一次启动会重建缓存，取第二次及以后的数据。
   - Geekbench 单核和多核，同样做 A/B。
2. **通过后持久化三个开关**：写进 `/var/lib/waydroid/waydroid.cfg` 的 `[properties]` 和 `/var/lib/waydroid/waydroid_base.prop`，
   做法和 `berberis.unified_native` 一样；重启会话后用 `getprop` 确认。这会改变所有应用的默认行为，要用户确认后再做。
3. **补完整档**：`0010b01b`、`bb40453d`、`98074a52` 只做了快速档。用三组基准各跑 3 轮：
   `benchmark-workspace/build-vector`、`build-scalar`、`build-contract`（乘加合并版本，用 `--fp-contract` 构建）。
4. **浮点继续扩展**（每项都要在 `NativeFpTest` 里加形式，并和精确路径对比）：
   - FRINT*（FRINTN/P/M/Z/A/X/I）、FCVTA*（远离零舍入，LA 没有对应指令，需要组合实现）
   - FRECPE/FRSQRTE 估算类指令（需要逐位精确的查表，可以用 LSX 向量化）
   - 定点转换、FCVTZU 的跨宽度形式、FCCMP、半精度
   - 向量 FCVTL/FCVTN（宽度转换）
5. **宿主调用**：现在每次约 78 ns（原生 3 ns）。perf 拆解里，区域出口和重新进入约占 25%。
   要去掉这部分，需要在区域内部直接发起宿主调用，牵涉恢复表、驻留状态、嵌套回调和信号处理，建议和第 6 项一起设计。
   其余可以单独做的：`__tls_get_addr`（线程局部变量走动态 TLS 模型，约 2%）、翻译缓存查找（`AllocateIfNecessary`，约 1.5%）。
6. **静态寄存器映射、区域直连、硬件返回预测**：设计在 `tests/translation-gap-20261110/STATIC_REGISTER_MAPPING_DESIGN.zh-CN.md`，
   按其中的阶段计划实施，工作量按周计。
7. **AOT 后台节流**：worker 改用 `SCHED_IDLE` 很简单；按系统负载暂停需要改 sepolicy（让 broker 读 `/proc/stat`），
   并通过 broker 到 worker 的管道协作，需要重新部署 system.img。Waydroid 里没有 cpuset，现有的 `ServiceCapacityLow` 不起作用。
8. **基准集**：把乘加合并版本加进默认的完整档；补充宿主调用密集和函数调用密集的负载。

## 5. 已知偏差与问题

- FPSR.UFC：原生浮点按宿主“舍入后判定下溢”的规则，在最小正规数边界上和 ARM 不同（ARM 在舍入前判定）。
- 懒惰 FPSR：客户机信号处理函数看到的 FPSR，可能缺少被中断区域尚未合并的异常位；处理函数正常返回后会补上，
  只有用 `siglongjmp` 跳出时才会丢失。读 FPSR（`MRS FPSR`）的区域自动退回每次读取的模式。
- 懒惰 FPSR 只在区域内所有浮点节点都能走原生路径时启用；否则每次慢路径调用都要保存和恢复 FCSR，反而更慢。
- 原神帧数受场景、机位、缓存状态和后台 AOT 影响很大，必须原地 A/B 才能比较。

## 6. 工作流程和工具

- **编译**（在 `lineage-waydroid-23.2` 下，最多 `-j8`）：
  `bash -c 'source build/envsetup.sh && lunch lineage_waydroid_loongarch64-bp4a-userdebug && m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests'`。
  必须用 `bash -c`，在当前 shell 里直接 `lunch` 可能会报 release config 错误。
- **候选库不部署也能测**：放进容器的 `/data/local/tmp/tg-<名字>/`，运行时用 `LD_LIBRARY_PATH` 加载。
  容器里的 `/data` 对应宿主机的 `/home/noctis/.local/share/waydroid/data`，不是 `/var/lib/waydroid/data`；文件用 `lxc-attach ... cat >` 传进去。
- **设备测试**：测试程序把翻译器静态链接进去了，直接在容器里运行即可；单个测试用 `--gtest_filter`。
- **性能测量前让设备安静**：`setprop ctl.stop berberis_aot`、强制停止第三方应用、`am kill-all`；测完 `setprop ctl.start berberis_aot`。
- **三方对照**：`scripts/run-native-translation-bench.py --build benchmark-workspace/build-<vector|scalar|contract> --output ... --variants native ... --perf-stat`。
  开发中途用 `--quick`（8 个负载、1 轮，约 5 分钟），单轮噪声约 ±6%；下结论前跑 3 轮完整档。
  变体在脚本的 `VARIANTS` 里定义，包括私有候选库的 `LD_LIBRARY_PATH`。
- **开销归因**：`dump-hot-code.py`（在设备上运行：采样，同时从 `/proc/PID/mem` 转储热区域代码）加 `annotate-hot-code.py`（本地反汇编并标注样本）；
  `berberis-cost-map-diagnostics.patch` 是按代码类别归因的诊断开关，没有合入源码。
- **调用开销**：`callbench/`，以及 `hostcall_loop.c`（只循环一种宿主调用，便于用 perf 拆解）。
- **应用冒烟测试**：`tests/translation-gap-20261110/app-smoke.py`，在设备上用 `nohup` 运行，避免本地会话中断。
- **容易踩的坑**：
  - 这个镜像里的 `monkey` 经 `sh -c` 调用时不会启动应用，用 `am start -W`。
  - `pgrep -f`/`pkill -f` 会匹配到 ssh 命令本身，模式里用 `[x]` 的写法。
  - 解释器在 LA 上直接用宿主浮点运算，不能当 ARM 语义的参考；参考应使用精确路径或 QEMU。
  - 共享浮点函数是否共享取决于进程历史（同一个函数体第一次出现时内联），比较代码大小时要关闭共享。
  - 原有基准集是 `-ffp-contract=off` 编译的，没有任何乘加指令。

## 7. 文件索引

- 报告：`tests/translation-gap-20261110/REPORT.zh-CN.md`
- 设计：`FP_POLICY_DESIGN.zh-CN.md`、`HOST_CALL_MASK_DESIGN.zh-CN.md`、`STATIC_REGISTER_MAPPING_DESIGN.zh-CN.md`（都在同一目录）
- 原始数据：工作区 `logs/translation-gap-20261110/`（各候选库、测试日志、基准结果、冒烟测试结果）
