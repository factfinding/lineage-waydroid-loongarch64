# 应用私有库自动 AOT：实现与 Waydroid 部署记录

2026-10-24 已完成实现、构建、备份、部署和龙芯 Waydroid 验证。解压或下载到应用私有目录的稳定 ARM64 ELF 库，在首次翻译查找时自动提交后台任务；首次执行继续 JIT，后台取得稳定快照并编译，之后查找可复用 AOT。无需预先把私有路径加入 APK 来源清单。

正式安装时间为 14:26:15 +0800。运行库 SHA-256：
`70717ce5d1773e955ecd3730ae3cd88e4e2e883ea60e06e6b939f9df7aabf769`。
本次仅原子替换 overlay 中的 `system/lib64/libberberis_arm64.so`，已有系统 broker、worker、管理应用通过该共享库获得新行为；其余五个部署组件未变，未替换 system/vendor 镜像或设备安全策略。[部署记录](../../logs/private-aot-20261024/evidence/deployed.json)；[候选组件摘要](../../logs/private-aot-20261024/candidate-hashes.json)。

实现与识别规则：

- 从正在执行的文件映射发现来源，不扫描所有私有目录，也不提前处理尚未加载的文件。普通应用 UID 拥有的只读普通文件描述符走新增 private lookup；broker 校验真实对端 UID、文件所有者和已安装来源登记，不按客户端提供的路径打开文件。
- 存储按完整 Android UID 和安装来源代际隔离，目录为 `/data/misc/berberis-aot/private-<uid>-<generation>/`。同一内容在不同 UID 下分别存储。代际由该 UID 的已登记安装来源身份集合生成；包来源核对后清理旧代际，防止卸载后 UID 重用命中旧仓库。
- 快照工作进程复制并计算 SHA-256，再次读取源文件，比较内容摘要、长度与前后内核元数据。持续变化的文件不发布产物。编译阶段仅接收关闭所有可写描述符后重新打开的只读快照；发布前再次核对来源版本和安装代际。
- 实际产物由内容摘要和运行库/编译配置标识。路径或 inode 改变但内容相同，在后台重新确认内容后复用原产物。元数据索引加快已有来源查找，加载器还验证源内容及代码分析窗口。相同路径、inode、长度下的内容更新也使旧索引失效，随后生成新产物。
- 首次请求只入队并返回未命中，前台继续 JIT；后台完成后通过只读 FD 和文件映射提供 AOT。源文件可以是普通可写缓存文件，但传入描述符必须只读。失败保持 JIT，并设置重试退避。
- 编译和快照工作进程降权为 UID 65534，无有效 capabilities，启用 NoNewPrivs。fs-verity 沿用 auto/off；不支持时仍以受保护目录、只读产物、内容校验和 UID 校验工作。SELinux 只检测系统现状，不切换模式。

核心实现为 `aot/private_service.cc`，由 `transport.cc` 自动分流，`system_service.cc` 管理仓库、队列及来源代际，`service.cc` 分派快照子进程。新增四项原生测试。源码另补充 SELinux 的描述符使用和已打开 app_data_file 读取规则，不授予私有目录遍历/任意路径打开权限。共十个文件增量，原有未提交修改保留，未提交或推送。[增量补丁](../../logs/private-aot-20261024/implementation.patch)；[文件摘要清单](../../logs/private-aot-20261024/changed-files.json)。

实际应用证据：

YouTube（UID 10144）正常启动，进程实际映射了以下两份私有 AOT 的可执行页，源库 SHA-256 与 AOT 记录一致：

| 私有缓存来源 | 源内容 SHA-256 | AOT 文件名 |
| --- | --- | --- |
| `/data/user/0/com.google.android.youtube/cache/berberis_extract/libavif_android.so` | `e18edf185c1f20e4b48ab6240a15bf593d8134b06b5fc44a6389217013cc2fd6` | `453f312015d52195adbe5d1b60397cfa93b751ebae3a50f822ef1019da2ca924.aot` |
| `/data/user/0/com.google.android.youtube/cache/berberis_extract/libcronet.151.0.7922.83.so` | `70d98c428aec5c83dec5bda489e2501a9631931fc3e14eb20a99e0ce066fb505` | `0d05f6d23fa8729e799873e916a7372a1a493f6536e5c180a0277b44a8bb2460.aot` |

采样还观察到 Google 服务、Google 搜索、Facebook、Instagram、Play 商店等，共十个实际进程映射私有 AOT；每个映射的仓库 UID 均匹配进程 UID。Google 服务与 YouTube 的相同 Cronet 内容位于各自 UID 仓库，未跨 UID 共用。[完整进程映射及内容比对](../../logs/private-aot-20261024/evidence/live-private-maps.json)。

14:31:12 的最终检查发现私有仓库已有 29 个 AOT 文件，总计 1,194,632,384 字节（约 1.11 GiB）。旧缓存的 memory=64 MiB、disk=128 MiB 配置仍保留，它们不限制新文件映射 AOT 仓库的总容量。这是仓库文件大小统计，不是常驻内存统计。[最终状态](../../logs/private-aot-20261024/evidence/final-check.json)。

测试结果：

- 完整原生套件运行 4,048 项，4,043 通过、5 项按条件跳过。旧持久缓存跨 exec 测试单独运行通过，子进程 3 次命中、0 次新排队。跳过项包括维护性能基准、特定 workload、默认禁用的跨 exec、超过 64 MiB 压力测试和仅子进程测试；本次未重复独立的大容量压力测试。[原生日志](../../logs/private-aot-20261024/evidence/tests/full-native.log)；[跨 exec 日志](../../logs/private-aot-20261024/evidence/legacy-final-cross-exec.log)。
- 四项新增原生测试覆盖：稳定快照可编译且修改真实代码后拒绝旧产物；UID/多用户/只读描述符检查；64 MiB 源文件并发写入时拒绝快照；拒绝非 ELF。
- 私有 broker 端到端测试：冷执行 JIT（0 次 AOT 命中）、暖执行 AOT（6 次命中）；拒绝外 UID 描述符；拒绝未登记 UID；同内容不同 UID 隔离；改路径和 inode 后复用同一产物 inode；相同路径/长度修改内容后旧产物未命中并执行新结果；服务重启后持久命中；删除 UID 登记及安装代际变化后清理、失效和重建。测试完成后已删除临时来源、私有测试仓库与应用夹具，生产数据未清理。[端到端结果](../../logs/private-aot-20261024/evidence/tests/system-test-results.json)。
- 原有安装库公共 AOT 服务仍返回只读可执行产物，错误 UID 请求被拒绝。[生产接口检查](../../logs/private-aot-20261024/evidence/production-probe.json)。
- 原生组件、SELinux 静态检查、systemimage/vendorimage 构建通过，构建并发不超过 8。[最终构建日志](../../logs/private-aot-20261024/build-cfi-limit.log)；[策略与测试构建日志](../../logs/private-aot-20261024/build-tested.log)。

候选测试发现一次实际兼容问题：把工作进程 RLIMIT_AS 设为 2 GiB 会阻止 Android CFI 建立大范围虚拟地址影子区。该候选仅用于私有测试，未正式安装。最终改用 RLIMIT_DATA 约束数据分配，保留 CFI 虚拟地址预留，随后重跑私有链路和完整原生套件通过。生产快照工作进程实测数据上限 2 GiB、虚拟地址约 12 GB、RSS 约 85 MB，UID 65534、有效 capabilities 为零、NoNewPrivs=1。[工作进程状态](../../logs/private-aot-20261024/evidence/worker-status.json)。

备份、保留与回滚：

龙芯宿主机备份目录为 `/var/lib/waydroid/deploy-backups/20261024-private-aot/`，已保留原六个组件、配置、停机时的 overlay 和系统元数据归档。归档逐项读检并下载至本地任务目录 `backup/`，SHA-256 校验一致。[备份摘要](../../logs/private-aot-20261024/evidence/backup-checksums.json)。这是组件、配置和系统元数据备份，不是完整应用数据镜像；元数据归档排除可再生的 `misc/berberis-aot`，原始应用数据和已有缓存原地保留。

部署前后 186 个包及 UID 一致（包含此前已安装的 AOT 管理组件），未安装/卸载应用、未清除应用数据；配置文件摘要、既有运行时属性和多窗口设置一致。宿主未重启，Waydroid 恢复 RUNNING，boot_completed=1、broker running、管理组件常驻；最终崩溃缓冲区为空。SELinux 始终 Disabled，fs-verity 未设置覆盖值，保持默认 auto；当前文件系统不支持 fs-verity 时正常运行。

如需回滚本次增量，在龙芯宿主机按以下顺序执行：

```sh
# 以 root 执行，停止 noctis 的 Waydroid 会话。
runuser -u noctis -- env XDG_RUNTIME_DIR=/run/user/1000 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus waydroid session stop
# 脚本要求容器已 STOPPED，并核验当前和备份摘要后只恢复运行库。
python3 /var/lib/waydroid/deploy-backups/20261024-private-aot/rollback.py
# 以 noctis 的图形会话环境启动。
runuser -u noctis -- env XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus waydroid show-full-ui
```

回滚目标为 `fb886824abb5ca6bd0edb98907e4c7686d56c9273f0817968202a75ff23c8cfb`，保留系统服务、应用数据及缓存。[回滚脚本](../../logs/private-aot-20261024/rollback.py)已语法检查和审阅；未为了测试回滚而撤销当前已验证部署。更早的 system-aot 回滚记录是历史部署的回滚入口，不能代替本次入口。

当前边界：

- 自动处理的是进入翻译路径、拥有稳定文件来源的 ARM64 ELF。网络下载不需要专门目录规则；实际网络下载行为未单独触发，测试以未登记于 APK 的私有 ELF 验证同一路径。匿名、持续自修改、仍压缩或加密的输入继续原有 JIT/解释路径。
- 源内容改变后的后续查找/加载会拒绝旧 AOT；运行中映射的修改沿用现有 guest 代码失效机制，并非任意外部写入都能立即中断已在执行的代码。安装代际失效依赖包来源核对，不宣称瞬时撤销全部既有映射。
- AOT 不增加指令覆盖率。缺失入口或编译失败仍走现有 JIT/解释回退；本轮未实现将后来发现的所有 JIT 入口持续合并进已存在 AOT。
- 队列最多 64 个待处理描述符、每 UID 最多 4 个待处理任务；私有流水线一次运行一个工作进程。每任务数据分配上限 2 GiB、CPU 上限 300 秒，快照前检查至少 256 MiB 磁盘余量。它们不构成 AOT 仓库 64 MiB 总容量限制。尚未实现磁盘压力下的 LRU 回收；过期安装代际会清理，但当前代际的旧内容可能继续占空间。
- APK 解压库目前进入私有内容仓库，未实现与 APK 公共仓库的来源桥接及跨仓库去重。
- 当前设备 SELinux Disabled；新增策略完成静态构建，没有 Enforcing 下的端到端运行证据。未切换安全模式进行测试，也未做可归因的整应用或游戏性能对照。
