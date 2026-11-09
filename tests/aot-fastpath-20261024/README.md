设备专用的 AOT 来源查询与 JIT 增量持久化测试。

运行前阅读 ../../docs/BERBERIS_AOT_FASTPATH_20261024.zh-CN.md 和工作区 DEVICE.md。
脚本中的路径、UID、旧/新测试程序位置对应本地龙芯 Waydroid；不要直接在其他设备运行。
run-tests.py 顺序执行相关回归、全套回归、大 AOT、来源查询和交替三轮缓存基准。
implementation.patch 是相对本轮开始时已经包含私有 AOT 等未提交功能的源码增量，不能假定可直接应用于上游 HEAD。
精确基线与证据位于工作区 logs/aot-fastpath-20261024；没有把生成的二进制或备份归档加入源仓库。
