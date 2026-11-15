# 项目状态与交接（2026-11-15）

这份交接只记录 11-15 的变化，其余内容以 `PROJECT_STATE_20261114.zh-CN.md` 为准。

## 1. 设备状态：没有变化

- 仍运行 11-14 23:52 部署的库 `aa8fff41`，17 个开关持久化。今天没有部署。
- 设备上只做了两件事：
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

延迟合并的结果（相对同一个库关闭开关，AOT 暂停）：0.973 / 0.971 / 0.970（乘加合并 / 向量 / 标量），最差的单项 1.012。见 `tests/fpsr-defer-20261115/`。

## 3. 发现（未修复）

- LoongArch 上的解释器对普通浮点运算完全不累计 FPSR 异常位（只有 x86 有 MXCSR 镜像）。
- 生产开关下，Lite 基础层代码产生的异常停在宿主 Flags 里，要等后面某个统一后端懒惰区域出口才合并；端到端测试里 1000 轮中有 999 轮读到错误的 FPSR。打开 `deferred_fpsr_flags` 后为 0。

## 4. 下一步（建议顺序）

1. 部署 `40c00141`，持久化 `berberis.deferred_fpsr_flags`（`call_inlining` 不开），需要用户批准。
   - 部署后 AOT 会按新的空闲优先级重建，可以确认 `berberis_aot` 组和 `SCHED_IDLE` 是否生效（检查方法见 `tests/aot-idle-20261115/` 第 4 节）。
   - 然后在空闲时复测 Geekbench。
2. 内联：先用热点转储查清 Reductions 和 ControlLoops 的退化，再加成本模型；之后支持 PLT/GOT 目标和 AOT（见 `tests/inline-20261115/` 第 4 节）。
3. 解释器补上 FPSR 异常位的累计，例如在 MRS FPSR 时镜像宿主 FCSR 的 Flags，和 x86 的做法一样。
4. 11-14 交接里其余各项不变。

## 5. 工作流程补充

- 用户的应用在前台时不要运行 `quiet.sh`（它会强制停止所有第三方应用）。基准脚本改为不杀应用，并在开始和结束时记录 `dumpsys power` 里的 `mLastUserActivityTime`。
- 部署后几个小时内 AOT worker 可能一直在满载编译。它跑在基准线程的 SMT 兄弟线程上时，噪声可以超过 20%。基准前用 SIGSTOP 暂停 broker 和 worker，结束后 SIGCONT。
- 构建脚本里不要用 `set -u`，`build/envsetup.sh` 会因此直接失败。
- 基准变体：`cur6`（已部署的库加生产开关），`dfbase`/`dfon`（`tg-defer`），`il0`/`ilbase`/`ilon`（`tg-inline`：两个开关都关 / 只开延迟合并 / 再开内联）。
