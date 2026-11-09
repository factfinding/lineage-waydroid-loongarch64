# 原神场景内 CPU 采样：2026-10-11

本轮是正常游戏负载分析，用户没有报告卡顿故障。已采集实机数据，未修改运行库、
JIT 配置、应用数据或缓存，也未重启游戏。结论是：CPU 大头在执行译后代码，
现场编译占比很小；持久缓存后台维护是一个有直接证据的通用优化点。
这不是帧率提升测试，也不能从热点占比直接推出可获得的 FPS 增益。

## 主要结论与口径

以最后一轮 **15:10:51～15:11:32 CST** 为主要依据：40 秒 perf 窗口，约 41.09 秒
`/proc` 观测；49 Hz `cpu-clock:u`，7,981 个样本，丢失/限流记录均为 0。
固定采集 27 个持续存活的线程，独立 `/proc` 统计确认它们覆盖原神进程
**98.19% 的 CPU 时间、98.18% 的用户态 CPU 时间**。下表百分比的分母是这些线程的
用户态样本 period 总和，不包括内核时间，也不是整机 CPU 占比。

| 样本落点 | 占比 | 含义 |
| --- | ---: | --- |
| Berberis 生成的 `/memfd:exec` 代码 | 77.07% | 译后代码执行，含生成的调度/桥接路径 |
| 原生 LA64 bionic `libc` | 10.81% | 内存/字符串、分配器、系统调用入口等；其中一部分服务于缓存维护 |
| Berberis 原生库 | 4.02% | 桥接、调度、缓存和翻译器自身等，不能全部算作编译 |
| 原生 Mesa/Gallium | 3.27% | 游戏进程内的图形驱动 CPU 工作 |
| 原生 ART | 1.72% | Java/Dex 解释执行及其他运行时工作 |
| 原生 `libcrypto` | 1.40% | 包含缓存校验使用的摘要计算 |

另按可恢复的原生调用栈统计，`TranslateRegion`/`TryLiteTranslate*` 路径出现于
15 个样本，约 **0.19%**；Java 解释路径出现于约 **1.48%**。
这些是调用栈包含关系，与上表重叠，不能相加。生成代码不具备完整原生展开信息，
编译数字应理解为“观测到的翻译调用链占比”，不是完整、无误差的编译计时器。
已足以支持“现场编译不是这段负载的大头”，不能把 77% 译后执行说成 77% 在编译。

原神总 CPU 为 **461.7%**（一个逻辑 CPU 满载记 100%；机器为 4 核/8 线程）。

| 线程 | CPU / 单逻辑 CPU | 观察 |
| --- | ---: | --- |
| UnityMain | 89.70% | 其用户态样本 90.56% 落在生成代码；等待调度约 1.08 秒 |
| NativeThread | 76.51% | 主要执行生成代码；尚未映射到有名称的 ARM 游戏函数 |
| UnityGfxDeviceW | 46.41% | ARM 译后图形调用及原生驱动工作 |
| berberis-cache | 43.00% | 相当于进程总 CPU 的约 9.31% |
| UnityMultiRende | 26.40% | 渲染工作；其余 Worker 等线程也在并行执行 |

整机 GPU busy 的 1 Hz 快照均值为 **15.33%**，瞬时范围 0～100%；原神 DRM client 83
的 gfx 引擎累计时间增量约为窗口的 **5.70%**。fd 134/135/141 属于同一 client，
只能计一次。没有“GPU 持续跑满”的证据；这些统计不能排除短时 GPU 等待，也不是
逐帧 CPU/GPU 临界路径分析。结合主线程占核与生成代码热点，当前优化重心更偏 CPU。

## 缓存线程的具体开销

原生 FP 栈已经将缓存工作定位到以下路径，不只是依据线程名推断：

```text
PersistentCodeCache::Impl::Run
  FileIdentity
    CaptureHotProfileRecord
      getline / read(/proc/self/maps)
      sscanf / __svfscanf / strtoumax

PersistentCodeCache::Impl::Run
  Persist
    ReadCatalog / SHA256
    复制旧记录，写入新分片
    fdatasync / renameat / fsync
```

最后一轮缓存线程的用户态栈样本中，映射/来源校验约 **48.82%**，`Persist` 约
**46.27%**。更早的独立缓存线程采样包含内核时间，共 641 样本，其中映射捕获路径
约 **53.98%**，持久化路径约 **28.39%**；这两个窗口和分母不同，不作直接对照。

该独立 20 秒窗口里，缓存线程自己的 `/proc/.../task/57953/io`：

- `write_bytes` 增加 **772,022,272 字节，约 736.26 MiB**；
- `wchar` 增加 **770,658,669 字节**；
- `rchar` 增加 **1,116,082,066 字节**。

这是内核对线程 I/O 的记账，`write_bytes` 不等于直接测得的 SSD NAND 写入量，
`rchar` 也包括读取 procfs。最后主要窗口中整个应用 `write_bytes` 增加约 998.09 MiB，
该值没有按线程拆分，不能全部归给缓存线程。

对应代码证据：

- [`hot_profile.cc`](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/hot_profile.cc)
  的 `CaptureHotProfileRecord` 每次打开并逐行解析 `/proc/self/maps`。
- [`persistent_code_cache.cc`](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_code_cache.cc)
  的 `Run` 对 batch 中每个 job 调用 `FileIdentity`；`Persist` 读取旧目录并复制仍保留的
  旧记录，重写临时分片后同步、替换。现有 20 ms/32 jobs 合批仍可能造成较多分片重写。

因此后续适合优先评估两个通用改进：在可靠的映射失效机制下复用映射索引/批量校验，
以及按分片合并写入、延迟批量持久化或追加日志以减少写放大。必须保留现有代码字节、
文件身份、映射失效和原子替换保证。本轮没有实现这些修改或关闭缓存做对照。

这是新部署库启动后的缓存继续填充阶段；缓存线程在早期窗口约占 0.7～0.85 个逻辑 CPU，
最后下降到 0.43。场景/后台工作及采样方式均有变化，不能把下降归为性能优化；
也不能断言完全热缓存后的长期成本仍相同。未证明减少该成本能等比例提高帧率。

## 回退与 Android 基础组件

最后窗口的 JIT 失败回退增量为 **0**，本进程累计值也为 0。普通冷解释计数仍增加
8,096，不能称解释器从未执行；该计数是冷入口次数，不是 ARM 指令条数或 CPU 百分比。
FP 样本只观测到 1 个 ARM 解释路径样本（约 0.013%）。

ART、bionic、Mesa 等实测都在参与工作；应用并不是把整个 Android 都作为 ARM 程序转译。
现有 Java/Dex 的 ART 解释执行限制仍存在，但在这个原神窗口里占比较小。该结果不能
推广到安兔兔 UX、Java 密集应用或其他场景。也未对闭源游戏内部的业务、动画、物理等
模块作名称归因，`NativeThread` 的业务角色仍未知。

## 采样器自身开销与验证限制

早期全进程 perf 发生忙轮询，本身约占 0.7～0.94 个逻辑 CPU。因此它们只作热点方向
交叉检查，不用其占核/等待时间当作无干扰基线。只加 `--per-thread --no-inherit` 的
短探针一度正常，但长窗口又出现忙轮询；不能称该选项单独解决问题。最终采用固定
27 个持续存活线程后，perf 子进程及 sleep 合计 CPU **0.158 秒 / 41.11 秒**，
约 **0.38% 单逻辑 CPU**。另外每秒读取 `/proc` 的 Python 采集器约耗 0.1 个逻辑 CPU，
不是零开销。只覆盖采样开始时指定线程，覆盖率已用独立进程/线程 CPU 增量核对。

DWARF 试采没能正常展开，且有 maps 处理超时，保留原始失败证据；改用 FP 后取得
可用原生栈。内核符号受 `kptr_restrict` 限制，没有更改系统设置；缓存专用采样中
原生用户态祖先仍可恢复。生成代码的完整 ARM 调用栈/每条指令成本未解析。

最初名为 `loading` 的 15 秒记录接近用户确认进入场景的时间，可能混合加载与游戏，
不作为纯加载阶段基线。`per-thread-check` 缺 TIME 字段导致文本导出失败，raw data
仍保留。权威最终窗口是 **`stable-threads`**，不是名字为 `scene-final` 的较早窗口。

## 版本、配置及原始证据

包 `com.miHoYo.ys.bilibili`，宿主 PID 57951 / Android PID 10306，starttime 1888224。
宿主 boot ID `e49a5f58-73a1-43fb-85f5-e27944722431`。
部署库 SHA256 `9a8e6a2f3e9df7b746a93ef664e0fb95929971382faef4af766241ee82e69530`，
build ID `00cd7e1ab1c45a07d19c3f6ec9c3db1a`。
Berberis 符号使用冻结的 candidate-verified 未剥离 ELF；PT_LOAD 推导 load bias，
核对安装 SHA、映射 inode、起止 maps 以及实时可执行段字节。
bionic/ART 也核对了安装 Build ID 与未剥离 ELF 可执行段字节，不套用旧版符号偏移。

64 MiB、ahead=1、disk=128 MiB、fallback_monitor=0 保持。最后窗口起止 runtime
属性相同，游戏 PID/starttime 与库 SHA 不变。没有写目标进程内存、ptrace、SIGQUIT、
游戏输入注入、属性修改、代码部署、缓存清理或游戏重启。

本地证据根目录 `logs/genshin-bottleneck-20261011-1454/`：

- `stable-threads/summary.json`、`callgraph-summary.json` 为主要定量结果；
- 同目录 `perf.data`、`perf-script.txt`、`perf-callgraph.txt`、`telemetry.jsonl`、maps 与属性快照；
- `cache-fp/` 为独立含内核的缓存线程采样；
- `perf-integrity.json`、`remote-manifest.json`、`preservation.json` 为完整性/运行状态证据；
- `capture.py`、`analyze.py`、`resolve-callgraphs.py` 为采集及离线解析脚本。

134 项远端采集文件（约 125.5 MiB）已下载逐项核对 SHA256；仅删除本轮远端采集目录，
原始数据和分析结果保留在本地。采样进程均已退出，游戏继续运行。

本轮未改变部署状态，原部署回滚点和未提交源代码保持。
