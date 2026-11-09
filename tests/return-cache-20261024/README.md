返回缓存实验：功能通过，性能未过部署门槛，默认关闭，未部署。

运行前阅读 ../../docs/BERBERIS_RETURN_CACHE_20261024.zh-CN.md 和工作区 DEVICE.md。
脚本是本地龙芯 Waydroid 专用，包含设备路径、测试 UID 和远程连接约定。
run-return-tests.py 在 CPU 2 上运行异常测试与七轮 5000 万次调用基准；run-full.py 执行完整回归与大 AOT。
device-tests.py/legacy-test.py 在独立进程显式启用缓存，不改系统属性。
源码增量基于本轮原始快照，不是上游 HEAD；二进制、备份、原始证据留在 logs/return-cache-20261024。
