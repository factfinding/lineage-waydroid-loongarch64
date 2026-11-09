# 持久缓存复用策略 — 2026-09-26

本轮实现对应 [只读策略分析](BERBERIS_CACHE_POLICY_REVIEW_20260926.md)，继续保留
多入口区域的独立序言、寄存器写穿、调度、异常恢复和完整 Build ID 失效规则。
工作区证据：`logs/jit-cache-reuse-20260926/`。

## 实现

- v3 分片目录增加文件身份摘要、翻译配置摘要、原始文件偏移、分析窗口长度及最多
  16 个入口偏移。读目录即可建立子入口到所属记录的索引，无需先解压所有机器码。
  索引最多保留 131,072 条记录；超出部分仍可通过首入口的普通按需查询使用。
- 子入口查询重建**原区域起点**的 ticket，重新校验完整源窗口、配置、映射及失效
  序号，按原点重定位，再选择当前入口的机器码；索引不能凭空授权数据区入口。
- `LoadWithStatus` 区分 Hit/Pending/Missing/Invalid/Contended。正常执行对待完成的
  读盘最多等待 8 ms；首次目录就绪另有最多 8 ms 等待。超时允许继续编译，避免
  无上限阻塞。上述是条件变量等待预算，不是整个查找函数的端到端硬实时保证。
- `GuestMapShadow::SetExecutable` 在更新可执行状态后仅排队通知。后台校验文件
  映射，按启动入口记录准备代码；首次实际翻译也可补发模块通知。原始应用线程
  在映射通知路径不读缓存文件、不等待预安装。匿名、可写和私有修改代码不持久化。
- 后台加载、重定位、安装真实可执行代码，随后在 TranslationCache 的失效锁下
  比较 epoch 并发布。仅补未翻译入口或升级基础层；不覆盖其他生产者、优化层、
  包装器或停止入口，保留旧基础层较长范围的失效覆盖。
- 每次后台切片最多 16 条/约 2 ms 循环预算；单次模块任务最多 16 MiB、进程最多
  64 MiB 机器码字节。对齐及代码池页开销另计。已有 16 MiB 解码记录池与新索引、
  已安装执行代码各自独立，不能将驻留记录池大小当成全部 JIT 内存。
- `v3-startup.bin` 独立记录首次请求顺序，写入队列拒绝机器码也不会丢掉全部启动
  线索。后台仍会在期限、退出或测试显式排空时合并保存；强杀会丢失尚未刷盘的尾部。
- 后台的分发表分配、入口检查和可执行代码安装参与已有 cache fork guard，避免
  宿主 libc fork 继承后台持有的共享锁；客体 raw clone 继续使用原有锁顺序。
- 新统计区分别名命中、等待、超时、缺失和锁竞争；另统计预安装记录/实际发布入口/
  已分配机器码字节。profiling 开启时输出 `persistent-preinstall`，计数按二次幂限频。

**最终版提前安装默认关闭**；12:31 部署时设备为 `berberis.code_cache_install_ahead=0`。
13:21 用户明确要求试用 64 MiB 记录池及提前安装，设备已设 memory_mb=64 /
install_ahead=1 并重启原神，驻留 62.33 MiB、提前安装 1,120 条/3,415 入口，
确认生效；源码默认不变。证据 `logs/jit-cache-64m-ahead-20260926/REPORT.md`。
只有显式 `berberis.code_cache_install_ahead=1` 或 `BERBERIS_CODE_CACHE_INSTALL_AHEAD=1`
才会尝试实验性提前安装，需要应用重启。按需等待和索引复用继续启用。`prewarm=0` 同时
关闭预热及提前安装。库更新会换 Build ID，因此新库首次运行需要重新积累缓存。
v3 磁盘预算最低 2 MiB，默认仍为 128 MiB；原 v2 分片保留，不计入新格式的预算。

## 验证入口

- `scripts/run-berberis-persistent-cache.py`：完整正确性和独立 exec。
- `scripts/run-berberis-cache-reuse.py`：无预热的首入口、无预热的子入口、提前安装
  三种独立进程配置，检查 ASLR 变化、结果值和暖进程零新增编译写入。
- `scripts/run-berberis-cache-workloads.py`：旧/新库，关闭/冷/暖缓存，八类独立 ARM
  参考结果；诊断接受前台命中或真实预安装日志。耗时不等同于游戏帧率。

初始实现 3,621 常规用例和独立 exec 通过；三种暖进程均命中 3 条、queued/written=0，
子入口模式 alias_hits=1，提前安装模式发布 4 个入口。初始新旧库 144 次计时运行全部
结果正确，关闭缓存的稳态差异 -18.36%～+2.60%；较大的波动不宜解释为代码生成改进。
最终候选追加宿主 fork 与后台安装并发测试，结果如下。

- `release-validation/`：3,622 常规用例通过；两项 opt-in 在全套跳过，跨 exec
  已单独通过，调用负载已在前序区域合并验证过。本轮新增 10 项常规用例。
- `repeated.log`：退出排空/重新启动与后台安装期间 libc fork 各重复 100 次，全过；
  后者每次包含 16 次 fork（合计 1,600 次）。
- `final-reuse-exec/`：关闭预热的首入口/子入口与提前安装三种暖进程各命中 3 条，
  queued/written 均为 0；子入口 alias_hits=1；后台发布 4 入口。实际生产库逻辑
  与最终候选一致，随后测试二进制仅修正下面所述的测试入队等待。
- `final-native-workloads/`：最终库的 144 次计时运行全部参考结果正确；原神仍运行时
  hash_bytes 的关闭缓存稳态中位数 +3.94%，超过脚本 3% 阈值，不能把该次运行标为
  性能门禁全过。结束原神后 `quiet-regression.json` 对该项交错运行 5 对，每次
  20,000 次迭代，144.040→143.690 ms（−0.24%），未复现退化。
- `final-validated-full/` 曾有一项旧 fixture 失败：重启 worker 后一次非阻塞 Store
  未入队，written=1 而非 2。测试原先误将允许的 admission drop 当作必定成功；
  现仅对计数明确的 admission drop 重试，并严格断言 queued/rejected，不能重试
  已接受后写盘失败。修正后完整套件与上述 100 次重复均通过。生产写入策略未放宽。

本轮未测量实际游戏帧率，也不能由合成负载时间或缓存命中数直接推出帧率收益。

## 初始候选部署及应用异常

候选于 2026-09-26 12:04:37 CST 以库 overlay 部署：

- SHA256 `f659ddb34b3fe4bb51ba867fcba2437ebc4192b37bc428038e6427a5fe281906`。
- Build ID `afa1ac0c4b2f787d2876497d8a19972b`。
- 回滚目录 `/var/lib/waydroid/deploy-backups/20260926-120434-cache-reuse/`，旧库
  SHA `e28a61f01d5c0ee003ba8fa5d0e82c6df88067ecffa0154c84e0dbaa2ae7c0a7`。
  旧库和 80 份 profile 已下载、核对 SHA，原始数据与 v2 缓存保留。
- 启动约 64 秒后 boot=1；24 秒的初次轮询超时不能当作系统启动失败。zygote 205 /
  system_server 449，宿主 boot ID 未变。无完整镜像、应用数据或源码提交改动。
- `postdeploy-full/` 再次通过 3,622 常规用例及独立 exec；`deploy/installed-probe.json`
  记录实际安装库八类 ARM 参考校验全对，八份探针 profile 无缺失编码、无 dropped。

### 原神复测及稳定性限制

各行是不同进程的累计快照，不能直接相减或作为帧率/启动耗时 A/B：

| 运行 | 缓存命中 | 子入口命中 | 预安装记录 / 发布入口 | 缺失 JIT 回退 | 观测 |
| --- | ---: | ---: | ---: | ---: | --- |
| 首次冷运行，Android 3688 | 2 | 0 | 0 / 0 | 0 | 12:08:20；新 build 正在积累 |
| 首次暖运行，5593 | 4,296 | 26 | 4,204 / 14,406 | 0 | 12:09:13；随后崩溃 |
| 关闭提前安装，5888 | 11,276 | 1,295 | 0 / 0 | 0 | 12:18:23；超过五分钟、到达登录入口 |
| 再开提前安装，6664 | 20,128 | 793 | 15,123 / 58,239 | 0 | 12:24:24；随后确认进入实际场景 |

`hits` 包含前台和后台成功加载记录；预安装入口数是发布数量，不证明每个入口都被执行。
高频执行已经安装的机器码不会再次增加 `hits`，不能以 `hits/(hits+misses)` 表示游戏
执行缓存命中率。第二次开启提前安装时 `index_records=22,843`，机器码提前分配约
32.52 MiB；进入场景后继续编译新路径，不能据此声称消除了冷编译或所有 miss。

首次暖运行 12:10:07–08：Unity 先报告 PlayableGraph 递归求值，随后客体空指针
`si_addr=0x8`，故障恢复后 guest PC `0x7ffbabd9bc20`，SIGSEGV 默认终止。
这是实际失败，不能以空 crash buffer 掩盖；证据在 main/system 日志
`deploy/warm-main.log` 和 events。关闭提前安装的对照及再次开启、进入场景的复测
暂未重现，因此**没有证明与提前安装存在因果关系，也没有修复这次异常的结论**。
第三次开启提前安装（Android 7695 / host 68292）也到达登录入口，
12:29:00 hits=28,991、alias_hits=1,834，预安装 16,324 条/62,932 入口，缺失回退 0。
用户明确反馈此前没有遇到这类崩溃。因此仍按疑似回归处理，不把单元测试或未重现
等同于排除问题；**最终版本隔离提前安装，不默认启用**。

回滚按 `DEVICE.md` 的库 overlay 流程，停止会话/容器后从上述目录恢复旧库，核对
哈希、启动图形会话并恢复监控属性。不要清除应用数据或两个格式的缓存。


## 最终部署：默认关闭提前安装

2026-09-26 12:31:49 CST 部署 SHA
`ac2ef342ab62e16d1f08c43c80613ebcc1f428893a9bb053b4a474d95dfac7dc`，
Build ID `f06cd37bd2b2454bbfda91de65b95825`。仅改变提前安装默认值及显式启用解析；
相关测试现在先确认默认预热不发布代码，再显式开启验证实际安装，fork/budget 覆盖保留。
`safe-release-validation/` 3,622 常规用例及独立 exec 通过，`safe-reuse-exec/`
首入口/子入口/显式提前安装三种配置仍全部通过。这个 build 会重新建立自己的缓存。
备份 `/var/lib/waydroid/deploy-backups/20260926-123147-cache-reuse-safe/` 保存上一 f659
候选和 82 份 profile，均已下载校验，未删除原始记录。回滚到本轮前的版本需使用上方
12:04 的 e28 备份。最终源码和库在 `final-source/`、`final-candidate/`；早期默认开启版
另存 `enabled-source/`、`enabled-candidate/`。最终运行证据在 `deploy-safe/`。

`safe-postdeploy-full/` 再次通过 3,622 常规用例及独立 exec，常规套件耗时约 58.5 秒。
`deploy-safe/installed-probe.json` 八类 ARM 参考结果正确，八份 profile 无缺失编码/丢失。
12:33:56 实际安装 SHA/映射核对通过，boot=1、IR/cache/prewarm/monitor/bundles=1、
install_ahead=0。宿主 boot ID 与本轮前一致，zygote 205/system_server 453。

最终 build 冷运行（Android 4798 / host 76178）到达登录入口；12:38:34 hits=0、
written=18,304、jit_fallbacks=0、preinstalled=0。独立校验分片为 18,308 条、
95,768 入口、31,137,299 字节。读计数和分片不是全局原子快照，因此相差 4 条正常。
随后同版本暖重启。

最终暖运行（Android 5537 / host 77194，starttime_ticks=1598253）实际进入游戏场景。
12:43:32：hits=16,078、alias_hits=2,501、index_records=18,309；preinstalled=0、
jit_fallbacks=0。完整进程映射、精确新 ELF 的计数器偏移、截图及 main/system/events
日志均保留；截至最终检查未再出现原神致命信号或 PlayableGraph 递归报错。
这验证了默认关闭提前安装时的真实暖启动复用及本次场景路径；**不等同于找到了初始
异常根因、排除了按需路径所有风险或完成长期游戏稳定性验证**。

仍有 misses=335,681、pending_waits=20,526、wait_timeouts=7,009，缓存写入
admission dropped=20,630。读盘等待、写入接纳上限及新路径编译仍然存在；本轮没有
可比的游戏启动/FPS 测量，不能宣称加载变快。这些缓存计数中的 dropped 不同于回退
监控的 dropped，后者本轮为 0。

最新全应用/原神比较基线：`deploy-safe/snapshot-postchecks/`。83 份导出文件，
当前 build 31 个进程/16 个包，含原神 4 个身份；dropped=0、缺口表 interpreted=0，
6 个拒绝编码仅 DC ZVA/BRK/GCS。普通冷解释仍存在（skipped=66,847,998）。
四槽会复用，后续比较必须核对 build/pid/uid/started_ns，不能跨 build 直接相减。

最终属性 IR/cache/prewarm/monitor/bundles=1、install_ahead=0；新库与映射、
Waydroid 会话和容器均已复核。现存 Instagram 的 setjmp/SIGILL 属于此前已知问题，
本轮未处理。源码未提交，原始应用数据、缓存、回退文件和备份均保留。
