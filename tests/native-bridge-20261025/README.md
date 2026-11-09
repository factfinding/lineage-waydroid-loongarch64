Native bridge 多目标缓存：收益与异常/失效测试通过，已部署。

先阅读 ../../docs/BERBERIS_NATIVE_BRIDGE_20261025.zh-CN.md 和工作区 DEVICE.md。脚本使用专用龙芯 Waydroid 路径、旧版冻结测试程序、SSH 约定和测试 UID，不是通用测试入口，不要盲目重放。
run-targeted.py 比较冻结旧 975 版本与候选；run-scheduling.py 生成 131072 条真实持久化记录，可能耗时数分钟，计时不包含生成过程。默认正常运行不启用计时。
新增/扩展 C++ 测试在 runtime/arm64 现有测试模块。补丁相对本轮原始快照，保留其他未提交修改；二进制/归档备份/原始证据留在 logs/native-bridge-20261025。
rollback.py 要求会话已停止，仅恢复运行库。
