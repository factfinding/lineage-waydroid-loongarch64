# 原神的函数级 AOT 实测（2026-11-21，库 `5d66eb0e`）

**测量条件**：已部署库 `5d66eb0e`，开关 `aot_function_units=1`、`aot_profile_units=1`。用户正常游玩，场景不受控，所以下面都是 app 级的观测，不是微基准。

## 两局对比

| | 第一局（17:2x 启动） | 第二局（17:56 重启） |
|---|---|---|
| `libyuanshen.so` 的产物 | 开局加载的最早版本，349 个单元。进程不会换用新产物 | profile 33.2 万个位置编出的版本，48,614 个单元，997 MB |
| 主进程映射的 v2 产物 | 15 个 | 15 个 |
| perf 10 秒采样中 AOT 代码的占比 | 12.9%，其中 `libMmoron.so` 12.2%，`libyuanshen.so` 0.04% | **27.7%**，其中 `libyuanshen.so` 18.5%，`libMmoron.so` 8.7% |
| JIT 代码池（`memfd:exec`）的占比 | 59.2% | 52.6% |

- 产物和库的对应关系，是拿产物里存的单元源字节和库文件同一偏移处的字节比对确定的（`genshin_artifacts2.py`）。
- 采样脚本是 `genshin-perf.sh`。

## 第二局的编译统计

统计开关是临时属性 `berberis.profiling=com.miHoYo.ys.bilibili`，从 17:54 抓到 18:04。用 `../tier2-p0app-20261119/p0app_report.py` 汇总，原始日志是 `genshin-startup-logcat.txt`。

各线程只在第 2 的幂次处输出累计值，所以下面的数字都是下限。

| | 一档 | 热升级（后台） |
|---|---|---|
| 安装 | 272,381 | 27,373 |
| 来自 AOT | **98,454（36%）** | 3,535 |
| 来自 JIT 缓存 | 7,204 | 6,352 |
| JIT 编译 | 166,723 | 约 17,500 |
| 编译耗时（各线程合计） | 53.6 s | 44.5 s |

- **代码池**：482 MiB。11-19 首次运行时是 720 MiB。AOT 代码直接映射自文件，不占代码池。
- **和 11-19 的对比**：11-19 首次运行，一档安装 114,201 次，其中 AOT 命中 21,572 次（19%）。两次游玩的时长和场景都不同，绝对数量不能直接比，但 AOT 所占比例从 19% 升到了 36%。
- **profile 的增长**：这一局里 `libyuanshen.so` 的 profile 只从 385,742 涨到 404,686。剩下的 16.7 万次一档编译大部分不在 `libyuanshen.so` 的新代码上，来源还没拆分。可能的来源包括：
  - 不在 AOT 清单里的 `/system/lib64` 客户库；
  - 已经收集到但还没编进产物的约 7 万个位置；
  - 落在单元里、但不是单元入口的区域起点。

## 文件

| 文件 | 说明 |
|---|---|
| `genshin-aot.sh` | 只读，列出原神进程映射的产物 |
| `genshin-perf.sh` | 10 秒 perf 采样，按 DSO 分类 |
| `genshin_artifacts2.py` | 产物和库的对应、CPU 占比 |
| `profiling-start.sh`、`profiling-stop.sh` | 打开、关闭统计，按 PID 停止抓取 |
| `genshin-startup-logcat.txt` | 第二局的编译统计原始日志 |
| `measurements.txt` | 两局的输出 |

## 剩下的一档编译按库拆分（18:1x）

数据来自 profiling 期间写下的 `perf-6673.map`。它只记录 JIT 安装，不包含 AOT 安装。脚本：`perfmap_by_library.py`、`yuanshen_misses.py`、`yuanshen_entry_timeline.py`、`yuanshen_unit_sizes.py`。

- **按库**：一档 JIT 区域中，`libyuanshen.so` 有 193,366 个（占全部 JIT 区域的 74%）。其次是：
  - `libMiHoYoMTRSDK.so`：6,128；
  - `libMmoron.so`：4,216；
  - `libtelemetry.so`：3,743；
  - `libgmesdk.so`：1,930；
  - `linker64`：1,577。
- **`libyuanshen.so` 的一档区域起点**（196,120 个），对照它正在使用的产物 `edef021b`（48,614 个单元、553,540 个入口）分类：

  | 起点位置 | 数量 | 占比 |
  |---|---|---|
  | 在单元中间，不是入口 | 106,111 | 54% |
  | 正好是单元入口 | 60,696 | 31% |
  | 不在任何单元里 | 29,313 | 15% |

- **入口处仍然 JIT 的区域**：它们分布在整局游戏里，不只集中在启动阶段。60,821 个里有 53,929 个（89%）所在单元超过 1 KiB。
- **原因**：AOT 装载单元时用 `CaptureCodeSourceRecord(pc, u.source_size)` 校验整个单元的字节，而这个函数会拒绝超过 `kMaxRegionBytes`（1024）的长度（`hot_profile.cc`）。
  - v1 的单元最长 512 字节，所以以前没有暴露。
  - 超过 1 KiB 的单元占单元数的 13%，却占代码量的 59.4%；这些单元的所有入口都查不中。
- **对其余两类的影响**：执行一旦从未命中的入口落进 JIT，函数内后续的区域起点也都在单元中间，所以"在单元中间，不是入口"那一类有相当一部分是这个 bug 连带出来的。
