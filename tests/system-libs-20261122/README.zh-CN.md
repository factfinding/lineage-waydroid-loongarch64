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

## 系统库优先（Berberis `dce874ec`，14:13 部署）

`f234193a` 把系统库设成优先任务，但它们和选中应用的源文件共用一个优先队列，按源文件 ID 排列，实际上是交错的。13:30 部署后，4 个 worker 先编的是原神和 B 站的库，系统库还有一半在排队。修复：重排队列时，每一轮都先放系统库。

`system-e2e.py order`：只开 1 个 worker；测试 broker 里放系统库，再借一个已安装应用的 UID 列出 27 个测试程序，并把这个应用设为选中，这样两边都是优先任务。

| 库 | 系统库全部完成 | 第一个应用源文件发布 | 结果 |
|---|---:|---:|---|
| `8968949d`（修复前） | 61 秒 | 11 秒，当时系统库 6/59 | 失败 |
| `808ffd11`（修复后） | 40 秒 | 41 秒 | 通过 |

设备测试 4471 个全部通过（测试程序 `921f6b9c`）。14:13 部署后第一次查状态时，系统库已经编完 58/59。

另外：部署会重启 Android，包管理器开机时会清掉 `/data/app` 下不属于任何安装包的目录，所以 `/data/app/p14-bench` 要重新放（`p14-bench.sh` 每次都会重放）。

`ld-android.so` 的"无入口"：它的代码段只有一条 `brk #0x1`，导出的 25 个 `__loader_*` 符号都指向它。这是 bionic 的占位库，运行时由客户机链接器冒充它、提供真正的实现，所以这段代码不会执行，也编不出单元。

## 文件

- `system-round.sh`：开发机上运行；部署测试程序和候选库，跑设备测试，再跑端到端测试。
- `system-e2e.py`：设备主机上以 root 运行；`start` 起测试 broker 并等系统库编完，`run` 对比接入和不接入时的产物映射、AOT 命中和 JIT 翻译数，`order` 检查系统库是否排在选中应用之前，`stop` 清理。
- `order-round.sh`：部署测试程序和候选库，跑设备测试和 `order`。
- `round.out`、`e2e-jit.txt`、`order-before.txt`、`order-after.txt`：本次输出。
