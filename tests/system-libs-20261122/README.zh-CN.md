# 客户机系统库进系统 AOT（2026-11-22）

Berberis `f234193a`，waydroid-desktop `4c93604`（0.7.0）。

## 背景

每个 ARM64 应用都会加载 native bridge 的客户机系统库：`/system/lib64/arm64` 下的 ARM64 版 libc、libm、libdl、libc++、liblog、libz 等 58 个库，以及客户机链接器 `/system/bin/arm64/linker64`。代理库（libEGL、libGLES 等）的 ARM64 桩也在这个目录里。

它们不属于任何安装包，所以 AOT 清单（由 BerberisAotManager 按安装包生成）里从来没有它们。结果是每个应用都要各自用 JIT 再翻译一遍这些库，再各自存进自己的 JIT 缓存。

## 做法

- **清单**：broker 每次 reconcile 时自己加入这些库。linker64 按固定路径打开，因为 system 用户不能列出 `/system/bin/arm64`（root:shell 0751）。
- **存储**：仍放在系统 AOT 仓库 `/data/misc/berberis-aot`。产物对任何 UID 都可用（库本身人人可读）；所有进程映射的是同一份页面。
- **策略**：`system on|off`，默认开，不受"选中模式"影响，排在队列最前。策略文件只在关闭时写 `system off`，旧库读到的仍是合法的默认策略。
- **控制**：`berberis_aot ctl system on|off`、`ctl clear system`、`ctl rebuild system`；`ctl status` 的 `system` 对象给出源文件数、任务数、已发布、大小、排队、失败、无入口和失败原因，正在编译的任务带 `system` 标记。
- **desktop**：翻译缓存页"预编译策略"里的"系统库"一行显示进度、大小和失败，可以开关和重新编译。
- **生命周期**：系统镜像更新会改变文件身份，Berberis 更新会改变键，两者都会让它们自动重编。
- **P1.4 的测试 broker** 写 `system off`，以便和之前的验收轮次可比。

## 验证（库 `8968949d`，测试程序 `ff057386`）

- 设备测试：4471 个全部通过（新增 `AotControlTest.PolicySystemLibraries`）。
- `system-e2e.py`：测试 broker 清单为空、模式为"选中"，所以只编系统库。
  - 59 个库 48 秒编完：58 个发布，共 216.8 MB；`ld-android.so` 没有代码入口（no-entry-points）。
  - scimark 以 root 和应用 UID（10100）运行时都映射了 3–4 个系统库产物，并命中 AOT。
  - 每次运行的 JIT 翻译数（perf map 条目，root）：

| scimark | 不接入 | 接入系统 AOT |
|---|---:|---:|
| fft 1024 | 590 | 182 |
| sparse 64 | 549 | 150 |
| lu 64 | 571 | 161 |

剩下的是 scimark 自身的代码（这个 broker 不编它），以及系统库里不是单元入口的位置。

## 文件

- `system-round.sh`：开发机上运行；部署测试程序和候选库，跑设备测试，再跑端到端测试。
- `system-e2e.py`：设备主机上以 root 运行；`start` 起测试 broker 并等系统库编完，`run` 对比接入和不接入时的产物映射、AOT 命中和 JIT 翻译数，`stop` 清理。
- `round.out`、`e2e-jit.txt`：本次输出。
