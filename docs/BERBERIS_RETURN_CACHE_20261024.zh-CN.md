# 带校验返回缓存：实现、实测与部署否决记录

本轮已实现并验证实验版本，但**不部署、不默认启用**。延长预热和测量后的七轮对照没有稳定收益，单一热点返回约慢 2.28%；未满足用户“测试通过后部署”的性能条件。原 Waydroid 运行库仍为 `c867874936a37eec3eee5d7693bd0ee1d8b091cc1afc76c4d88e282001e3734f`。

## 新版基线采样

在原运行库上重新启动原神 `com.miHoYo.ys.bilibili/com.miHoYo.GetMobileInfo.MainActivity`，对 UnityMain 以 99 Hz 采集约 12 秒用户态 CPU 样本，无丢样。此次是启动流程采样，不是相同大世界场景的帧率 A/B。采样后关闭本轮启动的游戏，按用户偏好改用独立程序比较。

JIT 的 `memfd:exec` 占 31.99%，主 AOT 映射 30.36%，翻译运行库 21.90%，libc 11.62%。可辨认的开销包括 native bridge 的 sigsetjmp/sigprocmask 和旧持久化缓存的索引/历史查找。以前的文本 maps 扫描没有再成为主要采样热点。没有证据证明 RET 是当前最大瓶颈，生成代码的占比也不能直接等同返回调度的占比。

证据：[采样元数据](../../logs/return-cache-20261024/sample-meta.json)、[DSO 分布](../../logs/return-cache-20261024/perf-dso.txt)、[栈与符号](../../logs/return-cache-20261024/perf-flat.txt)、原始 `genshin-new.data`。WSL 日志目录保留采样对应旧版 stripped/unstripped 运行库，避免用新版符号错配旧地址。

## 实现与安全边界

这不是 Apple Rosetta 2 实现的复刻，也没有加入 CALL/RET 配对影子栈或硬件返回预测优化。它是当前 ARM64→LA64 调度器的实验性 **RET 调度目录缓存**。

最初尝试 64 项“返回地址→实时入口槽”缓存，出现冲突退化；改为每线程一个 16 字节记录，保存已分配子表的地址和区域键。原有目录按 guest PC 低 48 位分成 24+24 位，故一个子表对应 16 MiB 客体地址范围。这里的 16 MiB 是目录索引粒度，不是可翻译代码容量上限。

```text
RET(actual_target):
    保留原有 pending-signal 检查与退出协议
    region = bits(actual_target, 47..24)
    offset = bits(actual_target, 23..0)
    if thread.return_hint.region == region:
        child = thread.return_hint.table
        jump load_current(child[offset])
    child = load_current(global_dispatch[region])
    entry = load_current(child[offset])
    if entry != NotTranslated:
        thread.return_hint.table = child
        thread.return_hint.region = region
    jump entry
```

每次命中仍使用真实返回目标的低 24 位，并读取实时调度入口。高位标签的处理与原目录一致；不会把目标验证缩减成仅比较区域后跳到固定代码。初始键为不可能的 `UINT64_MAX`，因此地址 0 不会误命中空指针。

子表在进程级 TranslationCache 生命周期内不移动、不释放；失效、替换、AOT 安装仍修改实时槽。不得缓存公共默认子表，因为第一次分配会替换其父目录指针。`entry != NotTranslated` 是已分配子表的充分条件，漏缓存已分配但未翻译的槽只影响性能。此方案继承现有并发发布/失效语义，不提供比原调度器更强的同步保证。

无需依赖调用深度或栈平衡；异常跳转、非局部返回按实际目标处理。只作用于 RET，普通 BR/BLR 调度不使用它。没有向生产热路径增加日志或计数器。

源码：[RET 调度](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/lite_translator/arm64_to_loongarch64/lite_translate_region.cc)、[线程记录](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/guest_state/arm64/include/berberis/guest_state/guest_state_arch.h)、[异常与基准测试](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/return_cache_loongarch64_test.cc)、[本轮增量补丁](../../logs/return-cache-20261024/implementation.patch)。补丁基于本轮开始时已有未提交优化的快照，不能假定能直接应用到上游 HEAD。

## 性能证据与决定

同一原生测试程序内生成 ARM64 CALL/RET 工作负载并翻译到 LA64，在同一 CPU（2）上交替开关，共七轮。每个样本执行 5,000 万次调用，另有约 100 万次预热，检查结果与停止地址。采用线程 CPU 时间；数字是包含调用、被调函数加法、返回及摊销循环控制的平均每次调用耗时，不是单条 RET 延迟。游戏关闭，系统服务维持正常状态。

| 场景 | 关闭缓存 ns/调用 | 开启缓存 ns/调用 | 耗时变化 |
|---|---:|---:|---:|
| 单一返回点／直接调用 | 3.8105 | 3.8975 | +2.28% |
| 16 个返回点／直接调用 | 5.0057 | 5.0052 | -0.01% |
| 16 个返回点／间接调用 | 6.6115 | 6.6100 | -0.02% |
| 8 个返回点／256 字节间隔 | 8.2848 | 8.2882 | +0.04% |

报告中只使用延长测量后的最终版本；早期短测曾显示 1%～2.5% 小收益，延长后未复现。单一热点七轮配对均退化。原紧凑目录查询已经很短，缓存省掉的目录计算被额外验证分支/记录读取抵消；不能仅根据少几条静态指令就宣布提速。

启用时每线程新增提示只有 16 字节，但最小调用基准生成代码从 532 B 增至 668 B（两个 RET 共增加 136 B）。无需调用侧维护仍未取得稳定改善。因此实验开关默认关闭，**不替换设备运行库，也不为了上线而关闭校验**。

证据：[完整数据与配对结果](../../logs/return-cache-20261024/benchmark-results.json)、[最终基准输出](../../logs/return-cache-20261024/return-bench.log)。初版目标缓存和第二版目录缓存的冻结二进制、结果保存在 `prototype-target-cache/`、`prototype-directory-cache/`；最终性能版本在 `prototype-scheduled-cache/`。

## 验证

新增八项正确性测试覆盖：

- RET x5、带标签目标、地址 0、不同区域及线程初始隔离；
- 默认子表第一次分配后仍能发现新入口；
- 目标失效、旧代码真实取消映射、替换为新代码；
- pending signal 与普通 BR 的原协议；
- 深度 8,192 的递归、模拟跨层非局部返回；
- 真实异步 SIGUSR1 后退出并继续执行；
- 缓存命中后真实 SIGSEGV，恢复精确客体 PC/寄存器，随后继续；
- fork 后保留的目录引用有效。

非局部返回是合成 guest 控制流，不能声称完整验证了所有 libc longjmp 或 C++ 异常实现。线程隔离测试也不等同高压并发失效证明。

实验默认开启版本完整原生套件 4,057 通过、7 项条件跳过；>64 MiB AOT 压力测试单独通过（68,159,000 B 生成代码、9 个窗口），跨 exec 复用和私有库冷 JIT／暖 AOT、UID 隔离、内容修改、包代际失效、broker 重启另行通过。最终默认关闭版本的检查结果见附录和原始日志。AOT 与 JIT 统一识别开关，选项追加为第 32 位，配置摘要包含选项及 ThreadState 大小；旧配置不能误复用新布局。

手动实验使用 `BERBERIS_RETURN_CACHE=1`（JIT 和对应 AOT 编译服务保持一致）。默认无环境变量时关闭，值 `0` 也关闭。设备属性 `berberis.return_cache` 同样识别 `1`；本轮没有写设备属性。AOT 服务集成测试只在私有测试进程中设置环境，不改系统服务。

## 设备与备份

没有部署、没有为本轮重启 Waydroid，没有改 SELinux 或 fs-verity 策略。保留应用与数据，不清理现有 AOT/JIT 仓库。仅创建和清理独立测试夹具。

初始六组件备份已生成并下载校验：[备份摘要](../../logs/return-cache-20261024/component-backup-sha256.json)，文件 `component-backup.tar.gz`，SHA-256 `3b9e049948ab34fdeb8847baee43de349fea2ae79ba69b4b244669dac42499a5`。源码原始快照为 `baseline-source.tar.gz`。因为部署被性能门槛否决，没有执行停机后的 overlay/系统元数据/应用翻译缓存归档，也没有声称完成全部应用数据备份。

主机记录 `/var/lib/waydroid/deploy-backups/20261024-return-cache`，开发机记录 `/home/noctis/aosp-la64/logs/return-cache-20261024`。`deploy.py` 已加入无条件退出保护，防止后续误用准备好的部署脚本。既有上次部署的回滚入口仍有效；本轮没有需要设备回滚的更改。

源码实验保留未提交，未提交或推送。后续应先围绕采样中的 host bridge 和持久化缓存查询做收益归因；真正的配对返回栈/硬件返回预测方案需要另外设计调用成本、失效和异常恢复，不能把本实验包装成该方案已完成。

## 最终核对（2026-10-24 18:11 CST）

默认关闭版本再次完整回归：4,057 通过、7 条件跳过；新增八项返回缓存测试显式开启快路径并通过。跨 exec 与私有 broker 测试在独立进程内设置 `BERBERIS_RETURN_CACHE=1`，再次通过；大 AOT 压力测试通过。运行库、AOT 工具、SELinux 策略、systemimage/vendorimage 构建通过。

最终实验运行库 SHA-256 `b8c3dff4d358a038cbdd5a45275b8aec8f8a68bb5446f33b3b7dfd92bc439d75`，**仅位于构建输出/测试目录，没有安装**。AOT broker/worker 与既有版本二进制摘要相同，相关逻辑由动态运行库提供。默认关闭版本与最终性能版的返回快路径相同，差异是默认开关及统一参数解析；性能测试显式设置开关。

设备验收：六个已安装组件的摘要全部未变、186 个包与 UID 未变、boot=1、broker running、SELinux Disabled、fs-verity 默认 auto、原有所有 Berberis 属性和多窗口配置保留；宿主机 boot ID 未变，崩溃日志为空。

证据：[最终构建](../../logs/return-cache-20261024/build-final.log)、[完整回归](../../logs/return-cache-20261024/evidence/tests/full-native.log)、[大 AOT](../../logs/return-cache-20261024/evidence/tests/large-aot.log)、[跨 exec](../../logs/return-cache-20261024/evidence/host/legacy-final-cross-exec.log)、[私有库集成](../../logs/return-cache-20261024/evidence/tests/system-test-results.json)、[设备状态核对](../../logs/return-cache-20261024/evidence/host/preserved-check.json)、[实验组件摘要](../../logs/return-cache-20261024/candidate-hashes.json)。

注意：源码/构建输出现在包含默认关闭的实验，设备仍是上一正式版本。未来若部署这一源码，ThreadState 大小和选项模式改变会使旧配置产物失配并重建；不能把“关闭开关”理解成与旧产物完全二进制兼容。本轮没有因此触发生产仓库重建。
