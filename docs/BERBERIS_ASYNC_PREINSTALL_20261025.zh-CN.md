# 预安装排序后台化：实现、证据与部署

已部署运行库 `7f683fc487ca3a3579c43c4d5d4166568bca6c9e1a1c4c658bf2bc9e0ab6ac00`，替换 `e7f9bbfecce630f29d2f3e6c04813ed9adf4ddc3ab4d987d41d12b78bb95ea9e`。最终设备核对时间：2026-10-25T15:01:12+0800。

## 行为和实现

本轮改动的是旧持久化代码缓存的模块预安装调度，系统 broker 文件映射 AOT 加载器继续沿用原有校验和失效机制。前台只持有不可变目录快照并去重入队；模块候选遍历、启动顺序查询及排序由现有低优先级后台线程执行。目录扫描也在私有快照上建立索引，完成后一次发布，旧目录的大量析构工作移出前台互斥区。

开启 install_ahead 时，需求请求未找到已校验的驻留记录就立即返回原翻译器走 JIT，不等待目录构建、磁盘读取或后台排序完成。已驻留且通过校验的记录仍可命中；未开启 install_ahead 时保留原有有界等待设置。这里的“立即”指取消主动条件等待，仍有必要的来源校验、元数据查询及短临界区，不是无锁或零 I/O 的实时保证。

后台任务持有目录快照、映射范围、来源身份、编译配置及映射代际。排序前后均检查停止状态、快照身份和代际；排序后重新打开选中来源，核对完整来源键、文件身份和可执行映射。逐条安装仍重新校验来源与内容，最终 PublishCachedRegions 校验代际，保留原 fork 锁顺序和异常恢复路径。排序结果只是调度提示，不能授权执行代码。

丢弃旧任务时只撤销与它匹配的观察标记和来源证明，避免删除同地址更新后的请求，也避免文件变更却没有映射通知时反复排序旧目录。重新扫描或停止恢复后使用新目录。任务队列、安装预算及启动历史上限沿用原设置，没有新增翻译容量限制。

```text
前台执行(pc):
    校验来源，取得当前目录快照
    查询可能的入口，在短锁内去重加入模块任务
    若有已驻留且通过内容校验的代码：使用它
    否则：返回未命中，由原翻译器 JIT

后台处理(task):
    若已停止 / 目录过期 / 映射代际变化：丢弃
    在任务私有数组中选取候选并排序（不持前台锁）
    重新验证来源文件、内容键、映射范围和代际
    若失效：只清理仍匹配该任务的旧证明与标记
    否则分片安装，每条再次校验，发布时检查代际
```

源码：[缓存实现](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_code_cache.cc)、[测试与基准](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_code_cache_test.cc)、[接口和统计](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime_primitives/include/berberis/runtime_primitives/persistent_code_cache.h)、[增量补丁](../../logs/async-preinstall-20261025/implementation.patch)。补丁相对本轮开始快照，保留已有未提交改动。

## 前台耗时对照

真实龙芯 Waydroid，相同正常 Store/catalog 流程生成 131072 条同模块记录和 16384 条启动历史；旧部署版本与候选分别测七轮单线程、七轮八线程同时请求，允许 CPU 2/3/4/5。缓存生成耗时约数分钟，不计入请求耗时。计时前等目录和预热就绪，不发送映射预通知，专门覆盖首次需求触发预安装的路径。

下表为墙钟中位数，单位毫秒。八线程列取每轮最慢请求；后台排序单独计时，未计入前台调用。

| 请求线程 | 旧前台请求 | 新前台请求 | 前台下降 | 旧前台排序 | 新后台排序 |
|---:|---:|---:|---:|---:|---:|
| 1 | 24.269 | 0.259 | 98.93% | 22.039 | 22.475 |
| 8 | 24.982 | 0.736 | 97.05% | 22.254 | 22.535 |

新版全部样本前台排序计数为零，每轮后台排序一次；重复请求没有重复入队。实际排序仍发生，并未通过关闭排序获得结果。安装预算设为 1 字节以隔离调度与排序开销，需求磁盘等待为 0；因此结果不能代表默认预算下全部冷启动耗时，也不能换算游戏 FPS。后台总工作量依然存在。测量选项默认关闭，无新增正常运行逐调用日志。

证据：[旧基准](../../logs/async-preinstall-20261025/baseline-bench.log)、[新基准](../../logs/async-preinstall-20261025/candidate-bench.log)、[全部样本及统计](../../logs/async-preinstall-20261025/benchmark-results.json)、[性能门槛](../../logs/async-preinstall-20261025/performance-gate.json)。

## 并发与失效验证

新增五项确定性测试，在后台排序后、来源复核前设置测试专用屏障：

- 后台暂停时八个前台请求全部返回；配置 50 ms 等待仍不发生主动等待；首次未命中代码先 JIT 执行得到正确结果。
- 旧映射任务失效后，新代际请求保留并成功安装。
- 文件内容改变但没有代际通知时旧代码不发布，旧来源证明被撤销，不反复排序旧目录。
- 可执行映射撤销后不发布代码。
- 排序期间停止安全退出；恢复后重建目录并成功安装。

屏障回调生产环境为空。完整原生套件 **4068 通过、10 条件跳过**；定向测试 21 通过、1 条件跳过。跨 exec 复用、超过 64 MiB AOT 映射、私有缓存库冷 JIT/暖 AOT、不同 UID 隔离、改路径复用、内容变更、包代际更新及服务重启均通过。原 native bridge 故障/信号恢复、并发注册和 fork 检查保留并通过。八个 ARM64 独立工作负载三轮对照通过 3% 回退门槛，部署后使用系统默认库再检查结果。

证据：[定向测试](../../logs/async-preinstall-20261025/evidence/tests/targeted.log)、[完整回归](../../logs/async-preinstall-20261025/evidence/tests/full-native.log)、[大 AOT](../../logs/async-preinstall-20261025/evidence/tests/large-aot.log)、[跨 exec](../../logs/async-preinstall-20261025/evidence/host/legacy-final-cross-exec.log)、[私有库集成](../../logs/async-preinstall-20261025/evidence/tests/system-test-results.json)、[八程序对照](../../logs/async-preinstall-20261025/workloads-summary.json)。

## 部署和回滚

运行库、测试、AOT 工具、SELinux 策略及 system/vendor 镜像构建通过；仅替换运行库，没有安装镜像或 SystemUI。停止会话后备份原组件、overlay/配置、系统元数据和应用旧 JIT 缓存，完整读取验证并下载 Mac 校验 SHA-256。备份不是全量应用数据镜像，可再生系统 AOT 仓库没有整体归档；应用数据保留原地。

186 个包及 UID、配置摘要均保持一致，SELinux 保持 Disabled，fs-verity 默认 auto，缓存容量和 install_ahead=1 等原属性未变，monitor=0，返回缓存仍默认关闭；宿主机未重启。运行库身份变化会按既有机制使旧翻译产物失配重建，首次运行可能重新编译；没有清空应用数据或手动清空缓存。

备份目录 `/var/lib/waydroid/deploy-backups/20261025-async-preinstall/`。回滚前停止 noctis 会话并确认 STOPPED，再运行其中 rollback.py，仅恢复旧 e7f9 运行库。部署后系统 broker 授权、只读可执行 FD、跨 UID 拒绝及 fs-verity 不支持时的 auto 回退验证通过。

证据：[部署记录](../../logs/async-preinstall-20261025/evidence/host/deployed.json)、[安装后八程序](../../logs/async-preinstall-20261025/evidence/host/installed-workloads.json)、[系统服务验证](../../logs/async-preinstall-20261025/evidence/host/production-probe.json)、[最终状态](../../logs/async-preinstall-20261025/evidence/host/final-check.json)、[备份摘要](../../logs/async-preinstall-20261025/backup-checksums.json)、[回滚](../../logs/async-preinstall-20261025/rollback.py)、[符号身份](../../logs/async-preinstall-20261025/symbols-identity.json)。源码与文档未提交或推送。
