# 项目状态与交接（2026-11-15）

这份交接只记录 11-15 的变化，其余内容以 `PROJECT_STATE_20261114.zh-CN.md` 为准。

## 1. 设备状态：22:22 部署了 `44d466ef`（并行 AOT 编译）和修好的 hwcomposer `c44bde52`；之前 20:48 部署了 `eed51b80`（AOT 入口发现、编译策略和控制接口），之前 18:15 部署了 `87859519`（AOT 编译预算与重试），之前 16:13 部署了 `8a8ab7f9`（FZ 原生化），13:51 部署了 `40c00141`

- **22:22 部署**（用户批准）：
  - 部署内容：
    - 库 `44d466ef…`（Berberis `48014f5f`，并行编译数 `workers`，默认 1）；
    - vendor overlay `hwcomposer.waydroid.so` `c44bde52`（`hardware/waydroid` `df4e570`：不再把非 dma-buf 当缓冲提交，缓存按 inode 校验）。
  - 备份在 `/var/lib/waydroid/deploy-backups/20261115-222252-workers-hwc/`。启动用了 66 秒。
  - waydroid-desktop 已更新到 `8a5243a`。
  - 页签模式现在能看到画面，详见 `tests/tabs-display-20261115/`。
- **20:48 部署**（用户批准）：库 `eed51b80…`（Berberis `42f77864`）替换 `87859519`，开关没有变化。
  - 库备份在 `/var/lib/waydroid/deploy-backups/20261115-204850-aot-control/`。启动用了 65 秒，崩溃缓冲区为空。
  - 系统 AOT 再次重建。没有写策略文件，所以模式是 all。`berberis_aot ctl status` 在正在运行的 broker 上可用。
  - 同时用 apt-get 安装了 waydroid-desktop 0.3.0 的 AOSC 包，附带安装了 sway、wayvnc 等依赖，没有删除任何包。
  - 翻译缓存页还要在图形会话里确认。
- **18:15 部署**（用户批准）：库 `87859519…`（Berberis `6daf5bc1`）替换 `8a8ab7f9`，开关没有变化，仍是 19 个。
  - 库备份在 `/var/lib/waydroid/deploy-backups/20261115-181523-aot-retry/`。
  - 启动用了 63 秒，崩溃缓冲区为空。
  - 系统 AOT 从零重建，第一次例行检查：`sources=1462 queued=1024 retries=0`。

- **16:13 部署**（用户批准）：库 `8a8ab7f9…`（Berberis `8be66e47`）替换 `40c00141`，并持久化 `berberis.native_fz=1`，一共 19 个开关。
  - 库备份 `/var/lib/waydroid/deploy-backups/20261115-161306-native-fz/`（`40c00141`），配置备份 `…/20261115-161307-native-fz-switches/`。
  - 启动用了 63 秒。19 个开关都读到 1，加载的是新库，崩溃缓冲区为空，AOT worker 仍在 `berberis_aot` 组里，策略是 `SCHED_IDLE`。
  - 开机后负载很高（16），而且熄屏冻结打断了探针，所以部署后的系统上还没有测出有效的 FZ 数据，要等设备空闲时再测。


- **部署**（用户批准）：库 `40c00141…`（Berberis `09b4839b`）替换了 `aa8fff41`，并持久化 `berberis.deferred_fpsr_flags=1`，一共 18 个开关。`berberis.call_inlining` 没有设置（保持关闭）。
  - 库备份：`/var/lib/waydroid/deploy-backups/20261115-135103-deferred-flags/`（`aa8fff41`）。
  - 配置备份：`/var/lib/waydroid/deploy-backups/20261115-135104-deferred-flags-switches/`。两个配置文件都只多了这一行。
  - 启动用了 65 秒。18 个开关都读到 1，zygote64 和 system_server 加载的是新库，崩溃缓冲区为空。
  - 正在重建的两个 AOT worker 都在 `berberis_aot` 组里（`cpu.idle=1`），策略是 `SCHED_IDLE`，I/O 优先级是 idle。
  - 还没有做应用冒烟测试。
  - 日志在 `tests/fpsr-defer-20261115/deploy/`，回滚方法见 DEVICE.md 顶部。
- 部署之前，设备上只做了两件事：
  - 在 `/data/local/tmp/` 下暂存了两个候选库：`tg-defer`（`1bb5c36f`）和 `tg-inline`（`40c00141`）。
  - 跑基准时用 SIGSTOP 暂停过 AOT broker 和 worker，结束后已经 SIGCONT 恢复。
- 用户上午跑的 Geekbench 7：单核 80（之前 52），多核 287（之前 226）。当时部署后的 AOT 重建还没完成。Clang 和 File Compression 两项更低，用户决定等下次大的部署后在设备空闲时再复测。

## 2. 新提交（Berberis 分支 `loongarch64/lineage-23.2`，本地，未推送）

| 提交 | 内容 | 开关 | 结果 |
|---|---|---|---|
| `f1ab9e0d` | AOT 编译子进程只用空闲 CPU：进入 cgroup v2 根下 `cpu.idle=1` 的 `berberis_aot` 组，并使用 `SCHED_IDLE`、nice 19、idle I/O | 无，直接生效 | 8 线程前台负载：原来 +15%/+36%（1/2 个 worker），改后 +1%。见 `tests/aot-idle-20261115/` |
| `aac8965b` | FPSR 标志延迟合并 | `berberis.deferred_fpsr_flags` | 见下 |
| 同上 | 修复 lazy FPSR 下 MSR FPSR 后旧标志被重新合并的问题 | 无，直接生效 | 对照实验确认这个问题存在 |
| `0a3958ec` | 非懒惰区域调用精确叶函数时不再保存/恢复 FCSR | — | 消除了 scalar 构建里 sor 1.25 等退化 |
| `09b4839b` | 小叶函数内联（第一阶段）、翻译缓存的代码依赖 | `berberis.call_inlining`，**保持关闭** | montecarlo 0.76～0.77，但 Reductions、ControlLoops 1.03～1.09，几何平均 0.998/1.005/1.020 |

候选库 `40c00141` 就是 `09b4839b` 的构建产物，内联开关在代码里默认关闭。

部署之后又做了 FZ 原生化（Berberis `8be66e47`，开关 `berberis.native_fz`，默认关闭，参与缓存键；**16:13 已部署并持久化**，见第 1 节）：

- 只开 FZ 时，原生浮点运算在输入守卫之后直接执行。守卫在执行前把非规格化输入、可能产生极小结果的乘除和窄化转去精确路径；加减和乘加的非规格化结果是精确的，就地刷成带符号的 0 并补上 UFC。宿主 Flags 因此在只开 FZ 时也准确，各处改为合并。
- FZ 小程序（ns/元素，向量 / 标量）：4.26 / 6.23 → **1.66 / 4.83**；不开 FZ 时不变（0.61 / 4.4）。
- 完整档（FZ 关）：1.002 / 0.999 / 1.001，没有回退。104 种运算形式 × 4 种 FZ 模式的逐位对比全部一致。
- 同一提交修复了测试环境：设备持久化延迟合并后，测试进程的跳板标志会被设成延迟模式，导致约 20 项旧测试失败；现在每个测试开始时钉住默认值。
- 候选库 `8a8ab7f9`。详见 `tests/native-fz-20261115/`。

傍晚又修了 AOT 编译预算和失败重试（Berberis `6daf5bc1`，没有开关，库 `87859519`，**18:15 已部署**，见第 1 节）：

- 原来每个编译进程固定只有 300 秒 CPU。176.7 MiB 的 `libil2cpp.so` 实际要 601 秒，Chrome 的 `libchrome.so` 要 665 秒，所以永远编不完。
  - 系统队列每次例行检查（约 15 分钟一次）都会把它们重新排到没编过的源前面。
  - 私有编译失败后 30 秒就重新复制、重新编译。
- 改后上限按每 MiB 6 秒计算（至少 300 秒），每失败一次翻倍，最多 4 小时。
- 系统任务的失败记在 `<key>.fail`，重试间隔从 1 小时开始每次乘 4，最长一周，并且排在新任务之后；私有任务的重试间隔从 30 秒开始每次乘 4，最长一天。
- 失败写进 logcat。设备上 `*Aot*` 测试 74 项通过。
- 部署后系统 AOT 会全部重建，产物估计 25 到 30 GB。详见 `tests/aot-retry-20261115/`。

晚上又改进了 AOT 的入口发现（Berberis `b7ac0b1b`，没有开关，**未部署**，候选库 `1f591d7f`）：

- 编译器也从 PT_DYNAMIC 找起点：DT_INIT/DT_FINI、init/fini 数组（包括 RELATIVE 重定位的加数），以及 DT_HASH/DT_GNU_HASH 导出的函数。
- 没有起点时，编译进程以退出码 3 结束。不带入口的任务不再重试；运行时带着地址来的查询立即排队。
- 编译进程的报错写进 logcat。
- 设备上 `*Aot*` 测试 78 项通过。候选库能编译 YouTube 的两个小库，皇室战争的 Dart 快照以退出码 3 结束。
- 详见 `tests/aot-roots-20261115/`。

最后加了 AOT 编译策略和控制接口（Berberis `42f77864`，没有开关，库 `eed51b80`，同时包含 `b7ac0b1b`，**20:48 已部署**，waydroid-desktop 也已安装，见第 1 节）：

- `<store>/policy` 保存全局模式（all / selected）、单个应用的开关和暂停状态，换库后仍然保留。
- `berberis_aot ctl status|mode|pause|resume|app|clear|rebuild` 可以按应用查看、清理和重建 AOT 与 JIT 缓存。
- 编译进程用管道协作式取消，因为跨 UID 无法 `kill`。
- waydroid-desktop（`8760d2d`）新增“翻译缓存”页、`waydroid-desktop berberis` 命令和 AOSC OS 适配。
- 设备上的单元测试和端到端测试都通过，详见 `tests/aot-control-20261115/`。

延迟合并的结果（相对同一个库关闭开关，AOT 暂停）：0.973 / 0.971 / 0.970（乘加合并 / 向量 / 标量），最差的单项 1.012。见 `tests/fpsr-defer-20261115/`。

## 3. 发现（未修复）

- LoongArch 上的解释器对普通浮点运算完全不累计 FPSR 异常位（只有 x86 有 MXCSR 镜像）。
- 生产开关下，Lite 基础层代码产生的异常停在宿主 Flags 里，要等后面某个统一后端懒惰区域出口才合并；端到端测试里 1000 轮中有 999 轮读到错误的 FPSR。打开 `deferred_fpsr_flags` 后为 0。

## 4. 下一步（建议顺序）

1. ~~部署 `40c00141` 并持久化 `deferred_fpsr_flags`~~：已于 13:51 完成，见第 1 节。等 AOT 重建完，在设备空闲时复测 Geekbench；需要时再跑应用冒烟测试。
2. ~~部署 `8a8ab7f9` 并持久化 `native_fz`~~：已于 16:13 完成。等设备空闲时，在部署后的系统上复测 FZ 小程序和 Geekbench（它的部分负载打开 FZ）。
3. ~~部署 AOT 编译预算与重试~~：已于 18:15 部署 `87859519`。接下来要看大库的产物有没有陆续发布、`.fail` 文件和 logcat 里的失败记录；顺带核实 Chrome 是否只用解压副本，如果是，系统 AOT 为它的 `base.apk` 编的那份可以跳过。
4. ~~部署 `eed51b80` 并安装 waydroid-desktop~~：已于 20:48 完成。接下来在图形会话里检查翻译缓存页，并按需要把模式改成 selected、标记关注的应用。
5. 内联：先用热点转储查清 Reductions 和 ControlLoops 的退化，再加成本模型；之后支持 PLT/GOT 目标和 AOT（见 `tests/inline-20261115/` 第 4 节）。
6. 解释器补上 FPSR 异常位的累计，例如在 MRS FPSR 时镜像宿主 FCSR 的 Flags，和 x86 的做法一样。
7. 11-14 交接里其余各项不变。

## 5. 工作流程补充

- 用户的应用在前台时不要运行 `quiet.sh`（它会强制停止所有第三方应用）。基准脚本改为不杀应用，并在开始和结束时记录 `dumpsys power` 里的 `mLastUserActivityTime`。
- 部署后几个小时内 AOT worker 可能一直在满载编译。它跑在基准线程的 SMT 兄弟线程上时，噪声可以超过 20%。基准前用 SIGSTOP 暂停 broker 和 worker，结束后 SIGCONT。
- 构建脚本里不要用 `set -u`，`build/envsetup.sh` 会因此直接失败。
- 解冻容器后要循环确认 `waydroid status` 显示 RUNNING，否则 `lxc-attach` 可能卡在刚被重新冻结的容器上。
- 17:00 起按用户要求把 Android `screen_off_timeout` 设为最大值 2147483647（约 24.8 天），容器不再因自动熄屏被冻结。脚本不要再临时改成 1800000，也不要在结束时恢复 60000；`logs/` 下的工作脚本已改好。
- ARM64 测试程序要经 `/system/bin/berberis_program_runner_arm64` 运行；直接执行会被宿主机的 qemu binfmt 接走。
- 设备属性会影响测试进程的跳板标志；测试监听器现在每个测试都钉住默认值。
- 基准变体：`cur7`（13:51 部署的库加 18 个生产开关），`fz0`/`fz1`（`tg-fz`），`cur6`（11-14 的生产开关），`dfbase`/`dfon`（`tg-defer`），`il0`/`ilbase`/`ilon`（`tg-inline`：两个开关都关 / 只开延迟合并 / 再开内联）。
