持久化缓存排序优化已部署；native bridge 仅成本测量和异常测试，生产路径未改。

运行前阅读 ../../docs/BERBERIS_BRIDGE_CACHE_20261025.zh-CN.md 与工作区 DEVICE.md。
脚本是龙芯 Waydroid 专用，包含固定路径、测试 UID 和远程连接约定；依赖 logs/bridge-cache-20261025 的已冻结构建和证据，不是通用测试入口。不要盲目运行设备脚本。
新增 C++ 测试位于源码 runtime/arm64，正常测试模块包含正确性测试，性能基准需按 run-targeted.py 显式启用。
补丁相对本轮原始快照，保留原有未提交修改；二进制/备份/原始证据不纳入此测试目录。
rollback.py 只用于停止会话后恢复旧运行库，不修改应用数据。
