# 应用加载时翻译后代码在做什么（金铲铲，2026-11-29 至 12-01）

目标是看清**我们翻译出来的 JIT 和 AOT 宿主代码**在应用加载时做什么、开销在哪里，不是逆向应用本身。全局元数据 `global-metadata.dat` 是混淆过的，我们不解密；运行时才恢复的代码片段也只统计位置，不导出、不分析内容。数据和游戏库副本在开发机 `logs/app-profile-20261129/` 下，`bin/` 里的游戏文件副本不得提交。

## 采集（设备宿主，root）

- `app-profile-start.sh TAG`：用 perf 以 499 Hz 采样（`perf record`），同时运行 /proc 线程采样器。
- `app-profile-stop.sh TAG`：停止采集，用 `perf script` 导出样本，然后趁应用还在运行时调用 `ap-capture.py` 保存：
  - 主进程的 Berberis perf map（需要设置 `berberis.profiling=<包名>`）；
  - 带样本的 JIT 区域的代码（从 `/proc/PID/mem` 读出，存为 `.jit.bin`，索引在 `.jit.json`）；
  - 带样本的 AOT 产物（经 `/proc/PID/map_files` 复制）；
  - logcat 里的 Berberis 日志。

  `/proc/PID/maps` 不保存；库的加载偏移由 `jit_misses.py` 从 logcat 的 `hot-interpreter pc= insn=` 行推出。

## 分析（开发机）

- `translated_mix.py`：按线程组、层级（AOT / JIT 首档 / 升档 / 持久缓存）和库，统计每个样本落在哪类宿主指令上，把样本分成互不重叠的几类：
  - 进入代码：落在入口的第一条指令上；
  - 运算；
  - 客户机内存访问；
  - 各类开销：状态访问、TBI、信号检查、宿主栈、LBT、FPCR 守卫、FCSR；
  - 控制流；
  - 寄存器搬运。
- `jit_misses.py`：区分 JIT 区域起点的成因，按 JIT 采样数加权。成因包括：
  - 起点就是 AOT 入口，但单元被拒；
  - 落在单元之间的短空隙里；
  - 产物没有覆盖；
  - 连锁（执行已经在 JIT 里，接着往下跑）；
  - 循环头；
  - 其他。

  它还统计单元覆盖率、无法解码的字，以及解释器日志里运行时字节和文件字节不一致的地方。
- `aot_functions.py`、`host_mix.py`、`annotate_unit.py`：从 AOT 样本反查客户函数，统计单元的指令构成，逐条标注单元的采样分布。
- `app_profile_report.py`、`describe_functions.py`、`il2cpp_runtime.py`：第一次采集（load1）时按库和函数汇总样本、给函数起名的尝试。启发式效果有限。

## 结论（load2，库 `75ed9e01`）

- 翻译后的代码占全部样本的 74.6%，占主线程的 85.5%。
- 主线程上，翻译后代码的时间分布：
  - 29.4% 落在入口第一条上，即经分派跳转到达的代价；
  - 运算 26%；
  - 客户机内存访问 16%；
  - 状态访问 10.6%。
- JIT 的成因（`jit_misses.py`，两个库合计）：
  - 58% 是运行时才恢复的代码片段：文件里的字节和执行的代码不同，所以 AOT 只能把它们空出来；
  - 21% 是因此被拒的单元（`source bytes`）；
  - 15% 是产物没覆盖的代码；
  - 循环头和连锁合计约 6%。

  "把落空地址补成入口"对这个应用基本无效。持久 JIT 缓存要求运行时字节和文件一致，所以这些片段每次启动都要重编。
- 后续的失败缓存实验见 `../aot-reject-20261201/`：它几乎无效；查找占锁的大头是每次查找固定的前置系统调用。
