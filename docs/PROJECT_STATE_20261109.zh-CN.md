# 开发机独立交接：2026-11-09

此文档是当前交接入口。旧 WORKSPACE_HANDOFF / RUNTIME_STATUS 的日期记录保留为历史；其中 native84d 和更早的“当前”不代表最新状态。

## 从哪里继续

工作区 `/home/noctis/aosp-la64`，开发机当前地址 `192.168.5.10`。源码权威是开发机各 Git 仓库，不是旧 macOS 镜像。Android 源码在 `lineage-waydroid-23.2`，集成资料在 `lineage-waydroid-loongarch64`。先读工作区 AGENTS.md；操作验证机前完整阅读 DEVICE.md。验证机使用开发机已有的 `la64-root` / `la64-device` SSH 别名。

本次只整理现有修改、文档和提交，不更换系统库、不重启应用、不推送远程。源码按所属项目提交；生成的 LLVM/Rust 安装产物、日志、压缩包和源码检查点留在原地，不混入源码提交。vendor/extra/init 是独立且干净的嵌套仓库，不加入父仓库。输入法预构建依赖先提交子模块，再提交父仓库指针。

## 已安装后端与验证边界

最后已验证安装版本是 **native88d（2026-11-03）**。本次交接没有重新读取设备运行状态，不能把它说成 11 月 9 日的实时运行结论。

系统 libberberis_arm64.so SHA256：
`05158b9c5ddfaa4b72b6929e7d27d4318f9c355e9a50634501271959002479f2`

统一 native / integer IR 已启用；浮点分类分析、共享精确浮点函数和自适应共享成本模型默认启用。区域优化、MachineIR、机器调度、生命周期切分的实验总开关仍关闭。新后端已经接入原生发码与信号恢复，但整体优化计划没有完成，不能称为完整优化编译器。

11 月 3 日证据：默认完整回归 4381 项，4358 通过、23 跳过、0 失败；组合实验 64 项，60 通过、4 跳过；4000 个性能样本完成精确语义对照；跨 exec 缓存、68159172 字节大 AOT 和独立 ARM 探针通过。没有本轮实际应用测试或 FPS 测量。共享函数主要节省静态代码；正常输入未证明普遍提速，部分编译耗时约增加 30%，特殊输入可能增加调用成本。

证据和计划在 [backend-state](../tests/backend-state-20261109/WORK_ITEMS.json)，详细结果在 [native88d 报告](../tests/backend-state-20261109/backend-fp-policy-20261103/REPORT.zh-CN.txt)，原始设计在 [实现方案](../tests/backend-state-20261109/ORIGINAL_DESIGN.zh-CN.md)。原始证据另存工作区 logs/developer-handoff-20261109。

保留 GPU 身份配置和 `VK_LAYER_LOCAL_genshin_copy_sync` 同步补偿。相关源码已收入 features/genshin-vulkan-workarounds；本次没有修改其行为。系统库回滚备份在验证机 `/var/lib/waydroid/deploy-backups/20261103-fp-helper-policy/`，按 DEVICE.md 流程回滚，不清理数据和备份。

## 剩余工作与已知问题

- MachineIR 仍只覆盖常用整数选择/发码，复杂浮点、访存和 flags 有 opaque 节点；完整分配器、跨区域寄存器 ABI、完整跨块/循环优化尚未完成。
- 浮点共享可继续缓存尺寸与拒绝原因，减少规划开销；公共代码缓存满和可执行分配失败的故障注入尚待补充。
- 冷解释 SIMD FMA 的 NaN 异常标志有历史问题。直接 JIT 探针通过不代表解释路径修复；探针阈值 0 不应变成全局阈值修改。
- 后端 240 个待提交文件中 239 个与旧 Mac 镜像一致；recovery_map.h 的每条恢复记录格式常量开发机为 1、旧镜像为 3。此次保留开发机源码，详见 SOURCE_RECONCILIATION.json。不要把该常量与 AOT/恢复表序列化版本混为一谈。未来改协议必须重新验证生产/消费两端。
- 输入法 libuv 的 Android API 条件编译修改是现有工作检查点，尚未重新构建；需重点检查禁用 ifaddrs 时返回路径。不得将归档提交当作已通过发布验证。

用户策略：面向所有 Android 应用，先做独立语义与性能测试；每项有效优化可单独开启，无效或回退的保留关闭。不要求此阶段实际应用测试。

## 开发机上的工作流程

运行 `python3 scripts/backend-workflow.py status` 校验最终 native88d 源文件哈希；运行 `python3 scripts/backend-workflow.py build` 在本机 Android 树构建后端，最多 8 并发。此工具不经过 Mac、不依赖旧 IP、不部署。

完整设备测试沿用 `scripts/run-berberis-microbench.sh`，先阅读脚本帮助、DEVICE.md 和保存的报告，构建/暂存独立候选再测试。完整正确性通过后才比较性能；候选安装需按 DEVICE.md 保存旧库和哈希，不能用旧历史 control/sync/deploy 脚本直接覆盖源码。tests 下历史脚本含旧 IP 和 Mac 路径，仅作为过程记录；当前 Git 源码和本入口优先。

## 本次检查

桌面 Python 单元测试：63/63 通过；Node 单元测试 4/4 通过，Vite 构建通过（lucide-react 有 use client 指令告警）。配置助手测试暂未执行成功：开发机系统 Python 缺少 pytest。Android、GPU、系统展开器及输入法依赖没有在本次归档中重新整树构建；历史运行证据仅覆盖各自当时的候选。源码差异检查和提交/补丁完整性检查结果见 SOURCE_CHECKPOINT_20261109.json 与 logs/developer-handoff-20261109。全部提交仅在开发机本地，尚未推送。

## 源码与备份索引

源码提交、各仓库 base/head/tree/branch 见 [提交清单](SOURCE_CHECKPOINT_20261109.json)。19 个源码提交均已在独立 Git 索引中重放补丁，重放树与提交树完全一致；各源码仓库工作区干净。后端 native88d 最后 8 个源文件校验值全部匹配。集成仓库提交可用 `git log -1` 查看，避免在同一提交中自引用其哈希。

工作区规则和设备操作流程另有版本化副本：[工作区指南](WORKSPACE_GUIDELINES_20261109.md)、[设备指南](DEVICE_GUIDE_20261109.md)。以工作区根目录实时指南为操作依据，副本供恢复使用。

`logs/developer-handoff-20261109/` 保存原文档、提交前差异、19 个可重放补丁、源码校验、未入库生成产物清单以及最近四轮原始证据。集成仓库 tests 中的历史 source / baseline / checkpoint / candidate 副本和生成日志被精确列入 .gitignore，文件未删除；真正源码在各所属仓库。历史 Python 修改脚本不保证可原样重跑；继续开发从正式源码和当前工作清单开始。
