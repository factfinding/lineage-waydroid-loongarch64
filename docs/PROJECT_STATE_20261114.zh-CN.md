# 开发交接：2026-11-14

本文档是当前的交接入口，取代 `PROJECT_STATE_20261113.zh-CN.md`（保留为历史记录）。
本轮细节见 `tests/gb7-fz-20261114/README.zh-CN.md` 和 `tests/regalloc-20261114/README.zh-CN.md`。
开发机地址已改为 `192.168.5.16`。

## 1. 设备当前状态

- **2026-11-14 23:52 第四次部署（用户确认，这是当前状态；用户说这次不用做冒烟测试）**：系统库 `aa8fff41…`（Berberis `17ac6687`），替换 `bb24004b…`。
  - 库的备份：`/var/lib/waydroid/deploy-backups/20261114-235203-chained-fp/`。
  - 新增持久开关 `chained_fp_mode`，现在共十七个。配置备份：`/var/lib/waydroid/deploy-backups/20261114-235204-chained-fp-switches/`。
  - 部署后：约 62 秒开机完成，十七个开关都是 1，crash 缓冲区为空。没有做冒烟测试。
  - 回滚：用上面那个确切的备份路径换回库。只回滚库也是安全的：旧库会忽略这个属性，它的跳板也不会切换 FCSR 模式。
- **2026-11-14 21:11 第三次部署（用户确认，已被 23:52 的部署取代；用户说这次不用做冒烟测试）**：系统库 `bb24004b…`（Berberis `20815d2b`），替换 `d5f0529f…`。
  - 库的备份：`/var/lib/waydroid/deploy-backups/20261114-211113-tails-bitwise/`。
  - 新增两个持久开关 `region_tails` 和 `bitwise_fp_skip_fcsr`，现在共十六个。配置备份：`/var/lib/waydroid/deploy-backups/20261114-211114-tails-bitwise-switches/`。
  - 部署后：约 58 秒开机完成，十六个开关都是 1，crash 缓冲区为空。没有做冒烟测试。
  - 回滚：用上面那个确切的备份路径换回库。只回滚库也是安全的。
- **2026-11-14 17:17 再次部署（用户确认，已被 21:11 的部署取代）**：系统库 `d5f0529f…`（Berberis `2ea33a0d`），替换 `78b6b2b1…`。
  - 库的备份：`/var/lib/waydroid/deploy-backups/20261114-171719-loopfreq-eager/`。
  - 新增五个持久开关（`loop_frequency_allocation`、`george_coalescing`、`sink_pure_nodes`、`callee_saved_gprs`、`eager_fp_environment`），现在共十四个。
    配置备份：`/var/lib/waydroid/deploy-backups/20261114-171728-loopfreq-eager-switches/`。
  - 部署后：约 60 秒开机完成，十四个开关都是 1，crash 缓冲区为空。
  - 冒烟测试（26 个应用）：
    - 23 个存活并加载了新库；
    - YouTube 用 MAIN intent 启动正常；
    - Gemini 交给 Google 应用接管，正常；
    - Clash Royale 仍是错误码 02。
  - 冒烟测试期间，Android 屏幕超时休眠导致容器被冻结。临时把 `screen_off_timeout` 调大后重跑通过，跑完已恢复成 60000，详见 DEVICE.md。
  - 回滚：用上面那个确切的备份路径换回库。只回滚库也是安全的。
- 以下是 13:09 部署的记录（已被上面这次取代）。
- **2026-11-14 13:09 已部署（用户确认）**：系统库 `78b6b2b1…`（Berberis `6721b7c5`），替换 `a52088ba…`。
  库的备份：`/var/lib/waydroid/deploy-backups/20261114-130926-fz-coalesce/`（`a52088ba`）。
- 持久开关（九个）：`unified_native`、`native_fp`、`lazy_fpsr`、`host_mask_cache`、`fp_result_insert`、`fpcr_flag`、`lbt_across_fp`，
  以及这次新增的 `fp_special_fallback`、`spill_slot_coalescing`。
  新增两项的配置备份：`/var/lib/waydroid/deploy-backups/20261114-130928-fz-coalesce-switches/`。`callee_saved_gprs` 没有打开。
- 部署后验证：
  - 约 60 秒 `sys.boot_completed=1`，crash 缓冲区为空。
  - 部署后的系统库直接跑 FZ 小程序（设备空闲时）：FZ 开 4.19 / 6.23 ns，FZ 关 0.64 / 4.13 ns。部署前 FZ 开是 26.4 / 30.5 ns。
  - 冒烟测试（同样 26 个应用）：24 个存活并加载了新库，没有崩溃或 ANR。YouTube 用 MAIN intent 启动（11 秒），正常。
    Clash Royale 仍是错误码 02，应用更新后混淆类名变成了 `qkavrickk.T`。
  - 第一次冒烟测试在开机高峰期（`system_server` 258%、两个 AOT worker 满载）中断：AnTuTu 启动超过 120 秒，脚本超时退出。
    同期 GMS 的同步服务和三个原生系统进程出现开机广播 ANR。负载下降后重跑一切正常，AnTuTu 5 秒启动。
    冒烟脚本已改成超时只记录、不退出（`logs/deploy-20261114/app-smoke.py`）。
- 回滚：按 DEVICE.md 用确切的备份路径换回库。只回滚库也安全，旧库会忽略这两个新属性。
- Geekbench 7 还没有在新库上重跑：11-14 上午那次单核 52、多核 226，测的是 `a52088ba`。
- 设备磁盘：2026-11-14 14:05 清理（用户确认）后占用 59%（剩约 185 GB），清理前为 80%。
  - `deploy-backups` 从 63 GB 降到 1.6 GB，只保留上面提到的 11-11 以来的五个备份。
  - 另外新增了当前镜像对的拷贝 `20261114-live-images-0926/`，SHA256 已校验，是在用镜像对唯一的另一份拷贝。
  - 容器 `/data/local/tmp` 只保留 11-12 以后的内容（394 MB）。
  - 删除清单和脚本在 `logs/cleanup-20261114/`。
  - 旧文档引用的更早备份路径（包括各轮的 `rollback.py`）都已不存在，详见 DEVICE.md 顶部。

## 2. 本轮完成（Berberis 本地提交，未推送）

| 提交 | 内容 | 开关（代码里默认关） | 建议 |
|---|---|---|---|
| `a64c0497` | FZ/DN 下原生浮点改走冷区的旧带守卫快路径；懒惰区域在特殊 FPCR 下退出时清除宿主标志，不再折叠；写 FPCR 的区域不启用懒惰 FPSR；`MSR FPCR` 时清除宿主标志 | `berberis.fp_special_fallback` | **启用**（修复回退） |
| `6721b7c5` | 溢出槽合并；`$s0`–`$s5` 加入可分配寄存器；寄存器分配度量测试 | `berberis.spill_slot_coalescing`、`berberis.callee_saved_gprs` | 启用前者；后者先关 |

关键数据：
- FZ 小程序（ns/元素，向量 / 标量）：FZ 开时从 26.2 / 30.5 降到 4.19 / 6.22，FZ 关时不变（0.64 / 4.18）。
- 不开 FZ 时，回退开关没有影响：几何平均 1.004，宿主指令数相同。
- 溢出槽合并的完整档：乘加合并 / 向量 / 标量组 0.987 / 0.987 / 0.996，lu 0.85。
- `callee_saved_gprs`：0.991 / 0.984 / 0.987，但 sparse 在三组里都慢 9～10%（热内层回边多出两条 `move`）。
- 正确性：设备完整套件 4400 项，4377 通过，23 项需显式开启的跳过，0 失败（默认开关、新开关全开各一遍）。

## 2a. 下午完成（Berberis 本地提交，未推送，未部署）

细节见 `tests/loopfreq-20261114/README.zh-CN.md`。新开关在代码里都默认关闭，都参与缓存键。

| 提交 | 开关 |
|---|---|
| `ae012507` | `berberis.loop_frequency_allocation`：按循环深度估计频率，内层回边优先合并 |
| `ae012507` | `berberis.george_coalescing`：Briggs 拒绝时再试 George |
| `ae012507` | `berberis.sink_pure_nodes`：后增量寻址和 SUBS 的新值挪到旧值最后一次使用之后 |
| `2ea33a0d` | `berberis.eager_fp_environment`：MSR FPCR 时就设好 FCSR，去掉每块一次的 FPCR 比较 |

- **库**：`d5f0529f…`，从 `2ea33a0d` 编出。17:17 已部署，见第 1 节；容器 `/data/local/tmp/tg-lf4/` 里也留了一份，供基准使用。
- **建议的组合**：四个新开关 + `callee_saved_gprs`。
  - 完整档，相对生产开关：0.928 / 0.928 / 0.900（乘加合并 / 向量 / 标量），没有一项慢于 0.999。
  - sparse 约 0.81，IndirectAddressing 0.84～0.87，lzma 约 0.87。
  - sparse 在上一轮回退了 10%，这次变成了提升。
- **消融**：在 21 寄存器全开的配置上，每次去掉一项，三个分配开关各有贡献（1.1%～2.7%）。
- **正确性**：
  - 默认开关完整套件 4402 项，0 失败。
  - 六个开关全开的测试程序，只有两项"默认关闭"检查失败（预期）。

## 2b. 晚上完成（Berberis `20815d2b`，本地提交，未推送，未部署）

细节见 `tests/calls-20261114/README.zh-CN.md`。

- **测量结果**：部署 `d5f0529f` 后，差距最大的几个内核（montecarlo、fft、Reductions、bullet）有 88%～100% 的时间都在生成的代码里，运行库和宿主 libc 只占很少一部分。
  调用开销实际上是区域切换：每次切换大约要多执行 45～60 条宿主指令，其中包括 3 次 FCSR 读。
- **新开关**（代码里默认关闭，都参与缓存键）：
  - `berberis.region_tails`：区域收集到 RET 或跳出窗口的无条件跳转时，如果前面还有指向前方的分支，就把提前返回的那段代码也收进区域。只对无循环的代码这样做。
  - `berberis.bitwise_fp_skip_fcsr`：浮点运算只有 FABS/FNEG 的区域，不再保存、设置和恢复 FCSR。
- **库**：`bb24004b…`。21:11 已部署，见第 1 节；容器 `/data/local/tmp/tg-tb2/` 里也留了一份。
  两个开关都开时，相对当前生产配置是 0.916 / 0.918 / 0.922（乘加合并 / 向量 / 标量），没有一项慢于 1.016。
  - montecarlo 0.67
  - Reductions 0.76～0.81
  - lu 0.87～0.92
  - fft 0.89
  - bullet 0.95～0.97
- **正确性**：默认开关的完整套件 4407 项，0 失败；两个开关全开时只有"默认关闭"检查失败，另有一次已知的测试时序问题。
- ~~部署 `bb24004b` 并持久化两个开关~~：已于 21:11 完成。

## 2c. 深夜完成（Berberis `17ac6687`，本地提交，未推送，未部署）

细节见 `tests/fpenv-20261114/README.zh-CN.md`。

- **新开关** `berberis.chained_fp_mode`（代码里默认关闭，参与缓存键）：在生成代码里，包括区域之间切换时，宿主 FCSR 始终保持客户机的舍入模式。
  - 只在 C++ 和生成代码之间的跳板里保存、恢复宿主模式。
  - 区域本身不再在入口和出口处理 FCSR。
- **收益上限**：先用只用于实验的开关测过。连标志合并也一起跳过是 0.882；只跳过模式处理（也就是这个开关的做法）是 0.913。
- **库**：`aa8fff41…`。23:52 已部署，见第 1 节。
  - 相对当前生产配置：0.912 / 0.908 / 0.920（乘加合并 / 向量 / 标量）。
  - 各内核：Reductions-flt 0.72～0.75，montecarlo 0.72～0.75，fft 0.77～0.80，bullet 0.90～0.94。
  - ControlLoops-flt 在标量组是 1.034，指令数相同，推测是代码对齐的影响。
- **正确性**：默认开关完整套件 4408 项，0 失败。全开构建只有"默认关闭"检查失败。
  - 新增的 `HostFcsrModeListener` 会在每个测试结束后检查宿主 FCSR 模式。
  - 它找到并修复了一个测试里一直存在的问题：交换 FCSR 的内联汇编缺少早写标记。
- ~~部署 `aa8fff41` 并持久化 `chained_fp_mode`~~：已于 23:52 完成。
- **注意**：设备没人用时，屏幕熄灭会冻结容器；网络也偶尔抖动。脚本的处理办法见上述文档第 5 节。

## 3. 下一步（建议顺序）

1. ~~部署~~：已于 2026-11-14 13:09 完成，见第 1 节。等 AOT 重建完，再在空闲设备上重跑 Geekbench 7（约 2.8 小时，由用户决定何时跑）。
2. ~~热回边合并~~、~~IR 顺序~~、~~FP 环境比较~~：已于下午完成，见 2a。
   ~~部署 `d5f0529f` 并持久化五个开关~~：已于 17:17 完成，见第 1 节。
   Geekbench 7 可以在这个库上重跑（由用户决定何时跑；跑之前要处理屏幕超时，否则容器会被冻结）。
3. **降低区域切换的成本**（通用，收益最大）：
   - ~~FCSR 模式在生成代码里保持客户机模式~~：已完成，开关 `chained_fp_mode`，见 2c。
   - 标志合并只在离开生成代码，或者客户机读 FPSR 时才做（上限 0.882，现在 0.913，还有约 3%）。这需要非懒惰区域在入口补做合并，信号处理也要相应处理。
   - ~~跳转表基址~~：不做。换成从内存读也要 2 条指令，还多一次访存。
   - RET 改用返回地址预测。
   - 小函数内联，包括经过 PLT 的调用。
   详见 `tests/calls-20261114/` 第 4 节和 `tests/fpenv-20261114/`。
4. **FZ 原生化**：FZ 下也走原生运算，只对非规格化的输入和结果加守卫。
5. 只配 15 个寄存器时，三个分配开关会让 lzma 的 IPC 下降（慢 4%～8%）。如果以后需要不开 `callee_saved_gprs` 的配置，要先查清原因。
6. 11-11 交接里其余各项不变：浮点继续扩展、宿主调用、静态寄存器映射、AOT 降优先级。

## 4. 工作流程补充

- 基准变体：`cur2`（已部署库 + 生产开关）、`racand`/`coal`/`callee`/`ra`（`tg-ra`）、`fzoff`/`fzon`（`tg-fz`）。
  每个变体都钉住全部开关，避免受设备上持久属性的影响。
- 度量测试 `RegisterAllocationQuality` 按边统计拷贝，但各边权重相同。sparse 的例子说明，看结果时要结合边的执行频率。
- 设备重启后，`waydroid.prop` 会根据配置重新生成，七个开关都会生效。
- 下午的基准变体：
  - `lfbase`/`lfsink`/`lfall`/`lfall21`，库在 `tg-lf`，已删除。
  - `lf4base`/`lf4eager`/`lf4r21`/`lf4r21e`/`lf4nolf`/`lf4nog`/`lf4nosink`，库在 `tg-lf4`。
- **容器冻结**：Waydroid 配置了 `suspend_action = freeze`，屏幕熄灭后整个容器的 cgroup 会被冻结。
  - 冻结期间测试会挂起；解冻（`waydroid container unfreeze`）后，管道输出可能丢失。
  - 长时间的测试要在容器里用 nohup 运行、输出写到文件，并用 `tests/loopfreq-20261114/keep-awake.sh` 定时发唤醒键。
  - 基准脚本自己会在每个用例前发唤醒键，失败时会重试。
- **跑基准前确认设备空闲**：`quiet.sh` 会强制停止所有第三方应用，跑之前先看前台是不是桌面（`dumpsys activity activities | grep topResumedActivity`）。
