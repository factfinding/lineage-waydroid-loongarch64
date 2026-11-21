# 按 profile 选函数的 AOT（P1.3）和 v2 编译预算（2026-11-21）

Berberis 提交：
- `f8766bbc`：P1.3，开关 `berberis.aot_profile_units`；
- `b0aabc7c`：v2 编译预算。

两者都在 `c77ea352`（膨胀分布诊断）之上。2026-11-21 15:55 已随库 `dadb8988` 一起部署，两个开关都已持久化，见 `../deploy-20261121/`。开关默认关；`aot_profile_units` 需要同时打开 `berberis.aot_function_units`。

测量用的候选库是 `5cc41302`（两个提交都包含在内），P1.3 单独构建的库是 `dae43423`。

计划见 `docs/BERBERIS_SECOND_TIER_PLAN_20261118.zh-CN.md` §8.5。

## 1. P1.3 的做法

- **消费端（app 进程）**：在已安装的大范围里，`TryMappedAot` 查不到时紧接着就是一次 JIT 翻译，于是把这个文件偏移记下来。
  - "大范围"指可执行段超过 32 MiB 的范围。
  - 偏移按范围分批发给系统 broker：攒满 4096 个就发；距上一批已过 30 秒时，下一个偏移到来也会触发发送。
  - 协议是 `Operation::kProfile`。请求里带源文件描述符和范围，偏移放在第二条消息里，最多 8192 个，不读回复。
- **broker**：
  - 像查找请求一样核对对端和源文件，只保留落在该范围可执行段里的偏移，合并进 `<profile key>.profile`，上限 2^20 个。
  - key 只包含文件身份和范围，不包含运行库版本，所以换库以后 profile 还在。
  - 大范围的 profile 不到 1024 个偏移时不排队编译。
  - 编过以后，profile 翻倍时重编；profile 有增长、之后 10 分钟没有新偏移时也重编。
  - worker 通过可选的第 13 个参数拿到 profile 的描述符。
  - GC 会删掉源文件已不存在的 profile。`ctl clear` 删除对应包的 profile，`ctl rebuild` 保留。`ctl status` 按包报告 `profile_offsets` 和 `profile_compiled`。
- **编译器**：新增 `AotBuildOptions::complete_function_bytes`（32 MiB）和 `profile_offsets`。
  - 超过 32 MiB 且有 profile 的范围，只编包含这些偏移的函数，外加显式入口。
  - 不再沿后继去扩展函数集合。
- **测试用的阈值**：`BERBERIS_AOT_PROFILE_MIN_BYTES`、`_MIN_OFFSETS`、`_BATCH` 只从环境变量读取，供私有测试 broker 和它的消费者把阈值调低。

## 2. 端到端测试

所用文件：`e2e-profile.py`、`gen_p13work.py`、`e2e-profile.log`。

在设备宿主上以 root 运行 `e2e-profile.py`。它不部署，也不碰已部署的 broker：

1. 在容器里用候选库另起一个 broker，带独立的存储和 socket，清单里只放一个源文件 `/data/app/p13-test/p13work`。
2. `p13work` 由 `gen_p13work.py` 生成，用 NDK 的 `aarch64-linux-android29-clang -O2` 编译。程序里有 300 个通过函数表调用的函数，另有 100 个从不调用的函数。
3. 把阈值调低：可执行段超过 4 KiB 就算大范围，16 个偏移即可编译，每 8 个偏移发一批。

结果（`e2e-profile.log`，全部 PASS）：

| 阶段 | 结果 |
|---|---|
| 没有 profile | 大范围不排队 |
| 第一次运行 | 报告 294 个翻译起点，没有 AOT 命中 |
| broker 编译 | v2 产物，293 个单元。覆盖了 300 个被调用函数中的 291 个，100 个未调用函数一个都没编 |
| 第二次运行 | 输出相同，有 AOT 命中。profile 只从 294 增加到 302 |

**为什么测试源放在 `/data/app`**：最初用 `/system` 下的 libc 做测试源，profile 一直是 0。原因是第 4 节说的设备号问题。

设备单元测试（全部 PASS）：
- `AotProfileTest`，9 个用例：格式、合并过滤和上限、编译时机、key、环境变量覆盖；
- `MappedAotTest.ProfileSelectsOnlyProfiledFunctions`。

## 3. v2 编译预算

所用文件：`calib-bench.sh`、`calib-bench.txt`、`summarize_calib.py`、`calib-summary.txt`、`exec_size.py`。

`calib-bench.sh` 在容器里运行 `CompileTimeBenchmark`，参数是 `BERBERIS_COMPILE_BENCH_AOT=1`，把 v1 和 v2 两种产物各完整编一遍。

v2 的完整编译会编出 `.eh_frame_hdr` 里的所有函数，所以编译时间跟着代码量走，和文件大小无关。

| 库 | 可执行段 | 文件 | v1 CPU s | v2 CPU s | v2 编的函数字节 | s/MiB 可执行段 | s/MiB 函数字节 | v2 产物 |
|---|---|---|---|---|---|---|---|---|
| libc.so | 0.5 MiB | 1.1 MiB | 7.2 | 3.9 | 0.52 MiB | 7.3 | 7.5 | 14 MB |
| libcrypto.so | 1.0 MiB | 1.6 MiB | 10.4 | 6.1 | 0.99 MiB | 6.2 | 6.2 | 30 MB |
| 明日方舟 libunity.so | 18.7 MiB | 19.1 MiB | 0.2 | 119.6 | 11.97 MiB | 6.4 | 10.0 | 557 MB |
| QQ libv8jni.so | 22.6 MiB | 23.2 MiB | 133.8 | 109.6 | 14.59 MiB | 4.9 | 7.5 | 462 MB |
| 皇室战争 libg.so | 25.7 MiB | 28.0 MiB | 0.2 | 78.4 | 6.11 MiB | 3.0 | 12.8 | 471 MB |
| 王者荣耀 libunity.so | 23.4 MiB | 28.8 MiB | 4.1 | 220.4 | 18.49 MiB | 9.4 | 11.9 | 819 MB |

- **v1 的数字很小**：去掉符号表的库，从根出发能走到的代码很少。明日方舟只编了 20 KB 客户代码，用了 0.2 s。
- **旧预算不够用**：v1 预算按输入每 MiB 6 s 计，最少 300 s。王者荣耀的 libunity 用掉了其中的 73%。一个接近 32 MiB、代码又密的库大约要 400 s，第一次编译会超时失败。
- **新预算**：`FunctionUnitCpuBudget` 按可执行段每 MiB 20 s 计，是实测最坏值的 2 倍；最少 300 s，每失败一次翻倍，最多 4 小时。
  - 任务参数打开了 function units 时，系统 broker 和私有服务都改用这个预算。
  - 按 profile 编译的范围只编其中一部分代码，这个上限对它很宽松。原神是 318 MiB 可执行段，上限 6380 s，实际要编的是 32.8 MiB，估计约 400 s。
- **产物大小**：完整编译出来的 v2 产物是可执行段的 17–33 倍，这就是 `tests/expansion-20261121/` 里测到的膨胀。数据驱动的恢复能把它降下来。

## 4. 发现：`/system` 下的库，AOT 和 JIT 持久缓存的身份校验都失败

所用文件：`devcheck2.sh`、`devcheck3.sh`、`devcheck4.sh`、`overlay-evidence.txt`。

这些检查都是只读的。前两个在容器里运行，`devcheck4.sh` 在宿主上运行。

- **现象**：客户 `/system/lib64/arm64/libc.so` 在每个进程的 `/proc/PID/maps` 里，设备号都是 `00:44`。这是 overlay 自己的设备号；最初误认为是下层 erofs 的，更正见 `../overlay-identity-20261121/`。而通过 overlay 路径做 `fstat`，得到的设备号是 `0x4b`。两者的 inode 相同（16706816）。
  - 在各个 app 自己的挂载命名空间里，`devcheck4.sh` 看到的也是这样。
- **受影响的检查**：下面三处都要求 `fstat` 的 `st_dev` 等于映射的设备号，所以 `/system` 下的库全部失败：
  - `runtime/arm64/aot/runtime.cc` 的 `TryMappedAot`，AOT 查找；
  - `aot/loader.cc`，单元装载；
  - `persistent_code_cache.cc` 的 `FileIdentity`，JIT 持久缓存。
  - `devcheck3.sh` 显示，当前没有任何进程映射了 `.aot` 文件。
  - `FileIdentity` 失败意味着 `/system` 库的 JIT 记录大概也存不下来。这一点是推测，还没验证。
- **不受影响**：`/data/app` 下的库在宿主的 ext4 上，没有这个问题。
- ~~原因未查：2026-11-19 的 perf 里还能看到 berberis-aot 映射的采样（15.9%），说明这个问题是后来才出现的。~~
  **更正**（同日）：这个问题一直都存在。`/system/lib64` 下的客户库从来不在系统 AOT 清单里，11-19 的 AOT 采样应该来自原神放在 `/data/app` 下的 `libyuanshen.so`。
- **已修**：修复在 Berberis `40fba234`，开关 `berberis.overlay_identity`。证据见 `tests/overlay-identity-20261121/`。

## 5. 设备测试

候选测试二进制，含两个提交。

- 全量设备测试：4450 个通过，24 个跳过，跳过的都是基准和需要手动开启的用例。
- 定向测试 `AotBackground*:AotProfile*:MappedAot*`：76 个通过，1 个跳过，跳过的是原本就跳过的 `MoreThan64MiBOfCodeLoadsTheLastWindowOnDemand`。

## 6. 部署需要什么

**写这份记录时还没有部署。** 部署已于 2026-11-21 15:55 完成，下面两件事都做了，系统库的问题也已修复（`40fba234`）。部署时需要做两件事：

1. 把 `berberis.aot_function_units=1` 和 `berberis.aot_profile_units=1` 写进 `waydroid.cfg` 和 `waydroid_base.prop`；
2. 系统 AOT 存储会按 v2 格式全部重建。

另外，第 4 节的问题修好之前，系统库的 AOT 不会生效。
