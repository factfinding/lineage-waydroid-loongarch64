# AOT 来源查询与 JIT 增量持久化：实现、合成测试及部署记录

2026-10-24。新版已部署到龙芯宿主机 Waydroid，部署后检查时间 16:33:56 CST。
运行库 SHA-256：`c867874936a37eec3eee5d7693bd0ee1d8b091cc1afc76c4d88e282001e3734f`。
上版：`70717ce5d1773e955ecd3730ae3cd88e4e2e883ea60e06e6b939f9df7aabf769`。
按用户最新要求，使用可重复的测试程序替代原神场景对比。

## 三轮对比结果

在同一台龙芯主机、同一个 Waydroid 中交替运行旧／新路径，取三轮中位数。
关闭原神进程以减少干扰，不清理应用数据，不修改安全模式或缓存配置。

| 项目 | 旧路径／上版 | 新版 | 变化 |
|---|---:|---:|---:|
| 12,000 条额外映射下，512 次来源识别的线程 CPU 时间 | 5,198.322 ms | 4.717 ms | 此环节约 1,102 倍 |
| 持续产生 256 条 JIT 记录时，分片逻辑写入量 | 17,291,551 B | 1,326,258 B | 减少 92.33% |
| 同一缓存测试，内核 `/proc/self/io` 的 `write_bytes` | 17,780,736 B | 2,121,728 B | 减少 88.07% |
| 同一缓存测试，进程 CPU 时间 | 209.997 ms | 187.259 ms | 减少 10.83% |
| 同一缓存测试，完整分片重写次数 | 183 | 0 | 小批更新改为追加 |
| 同一缓存测试，读系统调用次数 | 2,349 | 6,232 | 增量目录带来额外读取 |
| 同一缓存测试，写系统调用次数 | 532 | 357 | 减少 32.89% |

来源识别测试比较同一可执行程序中的原始文本扫描函数和新函数；不包含整个 AOT 查找、内容摘要、重定位或游戏执行时间。新路径每轮完成 512 次内核单地址查询，回退扫描为 0；核对的路径、文件偏移、指令内容均一致。
缓存测试比较保留的上版原生测试程序与新版测试程序，二者都使用已有的 `batch` 配置；每轮先生成 1,024 条种子记录，再每 20 ms 添加一条，共 256 条，最后验证全部新增记录可读。该负载有固定 5.12 秒输入节奏，因此总耗时约 5.14 秒不能当作吞吐性能指标。旧版 CPU 三轮为 315.485 / 209.997 / 208.310 ms，新版为 187.736 / 187.259 / 182.439 ms。

这说明先前定位的前台映射扫描和后台写放大明显下降；不能据此推算原神帧率或断言所有卡顿已解决。指令解释回退、渲染和资源加载仍未被这组程序模拟。

证据：[汇总与全部样本](../../logs/aot-fastpath-20261024/benchmark-results.json)、[来源识别原始输出](../../logs/aot-fastpath-20261024/evidence/tests/source-benchmark.log)、[旧版第一轮](../../logs/aot-fastpath-20261024/evidence/tests/cache-old-0.log)、[新版第一轮](../../logs/aot-fastpath-20261024/evidence/tests/cache-new-0.log)、[测试环境及程序摘要](../../logs/aot-fastpath-20261024/evidence/tests/benchmark-environment.json)。其余轮次保存在同目录。

## 来源识别的实现

模块加载、卸载以及客体 mmap/mprotect/munmap/mremap 已经汇入 GuestMapShadow 的 SetExecutable/ClearExecutable/Remap。本次在该汇合点登记或失效来源提示，AOT 的两处查询改用统一接口。

```text
模块加载或增加可执行映射：
    更新已有映射代际与客体执行属性
    失效重叠来源提示；登记起始 VMA
    通知原有 JIT 预安装队列

撤销执行属性、卸载或移动映射：
    失效重叠来源提示
    执行原有映射代际、翻译缓存失效流程

CaptureCodeSourceRecord(pc, length)：
    检查范围、溢出、ARM64 对齐和最大分析窗口
    使用 PROCMAP_QUERY 核验 pc 所在的当前 VMA
    拒绝可写、匿名、已删除、跨映射或不可执行来源
    核验设备号、inode、映射范围、文件偏移及路径
    读取当前指令字节，返回来源记录
    若内核／策略不提供查询接口，回退到原文本扫描校验

AOT 查找：
    使用统一来源接口
    保留既有 FD 身份、内容摘要、快照及现场指令校验
    保留映射代际检查后发布可执行结果的流程
```

索引仅是提示，不能独立授权代码：即便原生宿主代码绕过客体通知直接 mprotect/MAP_FIXED，新查询仍会核验当前内核映射。每次查询使用独立短生命周期 FD，避免 CLONE_FILES 继承描述符的影响；fork 纳入已有锁准备／释放流程。提示最多 4,096 项，淘汰后重新发现，不限制 AOT 的代码量或可识别库的数量。两个 AOT 检查点仍各进行一次单地址查询和必要校验，并没有以缓存证明代替现场验证。

旧内核或 ioctl 被策略拒绝时仍可正常 AOT/JIT，但会回退到文本扫描，因此这种环境不承诺同样的查询性能收益。JIT 后台批量验证仍保留原有合并扫描；本次缓存基准中双方都是 12 次扫描。

源码证据：[映射通知接入](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/guest_os_primitives/guest_map_shadow.cc)、[查询与失效](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/hot_profile.cc)、[AOT 来源查找](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/aot/runtime.cc)、[AOT 映射校验](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/aot/loader.cc)。

## JIT 缓存的实现

小批更新追加一个完整的、带校验目录的 v3 段，旧 payload 保留原位。读取时只接受完整段，同一 key 以最后一个完整记录为准，记录解压与校验流程保留。

```text
持有原有进程内 I/O 锁和跨进程文件锁：
    读取完整段，确定 committed_end 和最新记录目录
    验证、压缩本批新记录
    若追加后仍在分片配额内，段数小于 64，记录数不超限：
        打开相同 inode，拒绝不安全文件
        截断上次中断留下的未提交尾部
        只追加本批目录与 payload，再 fdatasync
    否则：
        合并最新记录，按原有配额淘汰较旧记录
        通常保留约 25% 空间供后续追加
        写临时文件，fdatasync，原子 rename，fsync 目录
```

中断或截断的最后一段不会使已完成的前缀失效；后续写入会清理未完成尾部。读者保留 inode 描述符，合并替换文件不会改变旧读者的偏移。段数上限和磁盘配额约束目录增长；达到阈值仍会合并，所以不是永不重写。增量目录会增加读调用次数，见上表；本轮实测 CPU 中位数仍下降。

上版单段缓存可由新版读取；上版遇到新版多段文件会安全退回 JIT，不能承诺回滚后继续复用这些新缓存。为此保留了旧运行库和全部 23 个已有应用的翻译缓存备份。此次未改变 JIT 的 64 MiB 驻留预算、128 MiB 磁盘配置，也未给 AOT 仓库加入该上限。

源码证据：[追加、读取、合并与 fork](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_code_cache.cc)、[缓存回归与维护基准](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/persistent_code_cache_test.cc)。完整改动见 [相对本轮开始状态的增量补丁](../../logs/aot-fastpath-20261024/implementation.patch)，共 9 个文件，之前的未提交修改保留。

## 验证

- 相关回归：93 项通过，3 个显式 opt-in 项在普通运行中跳过。
- 全套：4,049 项通过，6 个条件用例跳过，无失败；跨 exec、两类性能基准、大 AOT 测试另外运行通过。
- 新增验证包含：内容更新、权限撤销、原生 MAP_FIXED 绕过通知、删除文件、fork、模拟 ioctl 不可用时的安全回退、追加前缀保持、中断尾部恢复、损坏 payload 隔离、达到 64 段后的合并。
- 大 AOT：生成 68,159,000 B 机器码、26,750 个单元、9 个窗口；仅映射末尾 1,388,544 B 并实际执行成功。
- 私有库端到端：首次 JIT、后台 AOT、暖命中、跨 UID 拒绝、路径/inode 更换复用、内容改变失效、broker 重启、移除 UID、包代际改变全部通过。使用隔离仓库和测试文件，没有替换应用库。
- 部署后：没有库路径覆盖的 ARM64 程序输出 `AOTOK`；实际系统 broker 对合法 UID 返回只读 AOT FD，可建立 RX 映射，对其他 UID 拒绝。fs-verity 不支持时自动回退，未启用它。
- 运行库、服务、测试、SELinux 构建及 systemimage/vendorimage 构建通过；本次只部署运行库，broker/worker 二进制与现有版本摘要一致。

开发中修正了一次新测试漏初始化，以及两个依赖旧单段文件布局的测试断言；最终输出为上述通过结果。历史失败日志保留于 evidence/tests/attempt-*。损坏检测的原有单段用例保留，并另加跨增量段损坏隔离用例。

证据：[全量输出](../../logs/aot-fastpath-20261024/evidence/tests/full-native.log)、[相关回归](../../logs/aot-fastpath-20261024/evidence/tests/targeted.log)、[大 AOT](../../logs/aot-fastpath-20261024/evidence/tests/large-aot.log)、[跨 exec](../../logs/aot-fastpath-20261024/evidence/host/legacy-final-cross-exec.log)、[私有库集成结果](../../logs/aot-fastpath-20261024/evidence/tests/system-test-results.json)、[安装后执行](../../logs/aot-fastpath-20261024/evidence/host/installed-smoke.json)、[实际系统服务访问控制](../../logs/aot-fastpath-20261024/evidence/host/production-probe.json)、[运行库构建](../../logs/aot-fastpath-20261024/build-tested3.log)、[最终测试构建](../../logs/aot-fastpath-20261024/build-tested4.log)、[镜像构建](../../logs/aot-fastpath-20261024/build-product.log)。

## 部署、备份及边界

本次在停止 noctis 的 Waydroid 会话后完成离线备份和原子替换，再以 noctis 恢复图形会话。没有替换 system/vendor 镜像、应用 APK、应用数据库或应用资源目录。SELinux 保持 Disabled，fs-verity 保持 auto 默认值；64 MiB / install_ahead=1 / monitor=0 等原设置、多窗口配置和 186 个包及 UID 已核对一致。宿主机未重启。部署后崩溃缓冲区为空。Enforcing 模式未在当前设备上进行端到端验证。

宿主机备份目录：`/var/lib/waydroid/deploy-backups/20261024-aot-fastpath/`。
Mac 本地副本：`/Users/wuhaichen/Documents/Rosetta2/aot-fastpath-20261024/`。

- `component-backup.tar.gz`：旧运行库、服务组件、配置和部署前状态。
- `offline-overlays.tar.gz`：替换前 overlay 与 Waydroid 配置。
- `offline-system-metadata.tar.gz`：离线系统元数据；运行时 socket 不归档，AOT 仓库排除。
- `offline-translation-caches.tar.gz`：23 个应用原有 `code_cache/berberis-la64`，包含原神，约 211 MB 压缩归档。
- 所有归档在宿主机逐项读取校验，再下载到 Mac 核对 SHA-256；这些备份不是完整应用数据镜像。

回滚时先停止 noctis 会话，在宿主机以 root 执行备份目录的 `rollback.py`，再以 noctis 启动会话。脚本核对当前及旧库摘要后仅恢复旧运行库，不自动覆盖任何应用数据或缓存。必要时可从离线翻译缓存归档单独恢复，避免对应用数据库进行回滚。

[部署后完整检查](../../logs/aot-fastpath-20261024/evidence/host/final-check.json)、[备份摘要](../../logs/aot-fastpath-20261024/backup-checksums.json)、[候选组件摘要](../../logs/aot-fastpath-20261024/candidate-hashes.json)、[回滚脚本](../../logs/aot-fastpath-20261024/rollback.py)。源码和集成文档尚未提交或推送。

## 重现测试

在同一设备上使用保存的候选原生测试程序：

```sh
lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- env \
  BERBERIS_SOURCE_BENCH=1 \
  /data/local/tmp/aot-fastpath-20261024/candidate/tests \
  --gtest_filter=HotProfileTest.SourceDiscoveryBenchmark

lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- env \
  BERBERIS_CACHE_MAINTENANCE_BENCH=batch \
  /data/local/tmp/aot-fastpath-20261024/candidate/tests \
  --gtest_filter=PersistentCodeCacheTest.MaintenanceBatchBenchmark
```

旧缓存基准程序保留在 `/data/local/tmp/private-aot-20261024/candidate/tests`。不要同时运行多个性能样本。测试程序使用自己创建的临时源码及缓存目录，退出时清理；它们不扫描或改写真实游戏的缓存目录。设备专用顺序运行脚本见 `run-tests.py`，运行前按 DEVICE.md 核对目标与备份。
