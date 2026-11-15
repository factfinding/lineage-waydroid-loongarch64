# AOT 编译进程只用空闲 CPU（2026-11-15）

起因：部署新库后，系统 AOT 要把所有已安装应用的库重新编译一遍，期间 `berberis_aot_worker` 长时间占满一到两个核。11-15 上午的 Geekbench 就是在这种情况下跑的。

## 1. 原来的 `nice 10` 为什么不起作用

容器里的 cgroup v2 一路启用了 cpu 控制器，Android 又把每个进程放进自己的叶子组：

- 应用在 `apps/uid_N/pid_M`。
- AOT 的 broker 和 worker 在 `system/uid_0/pid_201`，每级 `cpu.weight` 都是 100。

cgroup v2 在每一层按兄弟组重新分配权重，所以：

- nice 值只在 worker 自己的叶子组里起作用，对应用来说它仍然占满一份顶层份额。
- 多线程应用的一份份额要分摊到它用到的所有 CPU 上，例如 8 个线程时每个 CPU 只剩约 1/8。worker 所在的那个核上，它反而占大头。
- 只把 worker 改成 `SCHED_IDLE` 也一样不行，理由相同。

## 2. 实测（宿主机 root 直接在容器的 cgroup 树里模拟）

做法：

- 前台负载：在 `apps/` 下放 N 个 awk 循环。python3 在这台机器上两个进程并行时各自慢 4 倍，不能用来测。
- 后台：一到两个忙循环进程，分别放在三种位置：
  - 现状：`system/uid_0` 下，nice 10。
  - 同一位置，改成 `SCHED_IDLE`。
  - 容器根下新建的组，设 `cpu.idle=1`，进程用 `SCHED_IDLE`。
- 真实的 AOT worker 在测量期间暂停。
- 每组 3 轮，取墙钟时间。脚本 `sched-exp.sh`，原始输出 `sched-exp-2.txt`。

| 前台线程数 | 无后台 | 现状 nice 10 | 只改 SCHED_IDLE | 根下 `cpu.idle` 组 |
|---|---:|---:|---:|---:|
| 1 | 2.87 s | 2.88 | 2.87 | 2.87 |
| 8，1 个后台进程 | 5.25 | 6.02（+15%） | 6.07（+16%） | **5.30（+1%）** |
| 8，2 个后台进程 | 5.25 | 7.16（+36%） | 7.00（+34%） | **5.28（+0.6%）** |
| 4，1 个后台进程 | 2.90 | 4.18 | 4.14 | 4.04 |

4 线程那一行是 SMT 造成的：4 核 8 线程的 3A6000 上，逻辑 CPU 还有空闲时，内核就会让后台进程跑在某个前台线程的兄弟线程上。这种情况调度策略管不了。

## 3. 改动（Berberis `f1ab9e0d`，不需要开关）

- broker 启动后（已经是 system UID）在 cgroup v2 根下创建 `berberis_aot`，写 `cpu.idle=1`。如果这个组已经存在且属于自己，就沿用。
- 每个编译和快照子进程 fork 后、降权前，先把自己移进这个组。
- exec 之后切到 `SCHED_IDLE`、nice 19 和 idle I/O 优先级。
- 每一步都是尽力而为。没有可写的 cgroup v2 根或 cpu 控制器时，子进程留在 broker 的组里，只用 `SCHED_IDLE`。编译失败照旧回退到 JIT。

测试：设备上 `AotBackground*:AotSelinux*` 共 16 项全部通过（`test-background.log`）。其中 `ChildJoinsTopLevelIdleGroup` 在容器真实的 cgroup 根下建测试组，验证子进程确实进入了该组，测完删除。

## 4. 部署后怎么确认

- `cat /sys/fs/cgroup/lxc.payload.waydroid/berberis_aot/cpu.idle` 应为 1。
- worker 运行时，`/proc/<pid>/cgroup` 是 `0::/berberis_aot`，`chrt -p <pid>` 显示 `SCHED_IDLE`。
