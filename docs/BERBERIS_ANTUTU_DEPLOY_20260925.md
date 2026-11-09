# 安兔兔修复库部署（2026-09-25）

部署时间：2026-09-25T13:55:16.643364+08:00；最终检查：2026-09-25T13:59:03,564573730+08:00。
已安装 SHA-256 `b54600f6da72eb100413d6aced7d56eff47c17af1322adab1a1ae2356fae3bcd`，build ID `10f5ced967cfe2984b2cc207b1149029`。
仅替换 Berberis 库 overlay，不是完整镜像发布。

- 已停止用户 session/container，备份旧 SIMD-tail 库和 53 份旧回退记录。
  备份：`/var/lib/waydroid/deploy-backups/20260925-135515-antutu-coverage/`；归档下载后逐文件 SHA-256 校验通过。
  旧库 SHA `7344d01db2274207f77bc5b3870cf49a19ece49a4e7ff850c577f3e777179278`。
- 原始回退文件保留，未清理应用数据或持久代码缓存，镜像和历史备份保留。
- 以 noctis 启动图形 session；Android boot completed=1，session/container RUNNING。
  mounted 库哈希/build ID 与冻结候选一致；zygote 207/system_server 462 映射新库，无 deleted 映射。
  启动初查 crash buffer 为空；13:57:39/13:57:56 Instagram PID 3549/4105
  再次出现既有 `setjmp checksum mismatch`，未观察到框架重启。宿主 boot ID `5ba34642-d7af-43a4-b858-99e1ad2e5862` 未变。
- mode=lite-translate-or-interpret，IR、code cache、prewarm、monitor 均为 1，磁盘/内存缓存 128/16 MiB。
  monitor 非持久，今后重启 Waydroid 仍须恢复。初次 24 秒 boot 等待窗口不足，继续等待后正常启动；未额外重启。
- 部署后完整设备测试 2,650 项 + 单独跨 exec 1 项通过，共 2,651 项。
  使用实际 `/system/lib64/libberberis_arm64.so`、不设 LD_LIBRARY_PATH 的三组 ARM 探针
  输出与 QEMU 一致；监控来自运行属性，被测普通编码没有回退，dropped=0。
- 新采集基线 `logs/jit-antutu-coverage-20260925/deploy/initial-records-compressed/`：
  导出 54 份新旧文件，按 build ID 筛选为 9 个进程、6 个包，
  dropped=0、skipped=8,213,628。只有 SVC（19,100 次解释）、DC ZVA/BRK（只拒绝）。
  基线没有安兔兔/原神；日志显示 13:58:14 安兔兔启动，本次未主动启动或完成跑分。
  不能从启动基线推断全部场景零回退。

本轮包含已验证的跳转越界修复和 79 个普通编码覆盖，见
[源码与测试报告](BERBERIS_ANTUTU_COVERAGE_20260925.md)。
旧 build 回退不能算新缺口；后续按 app/build_id/pid/uid/started_ns 扣除本基线。

部署证据：`logs/jit-antutu-coverage-20260925/deploy/` 下 `deployment.json`、
`old-fallback-profiles.tar.gz`、`final-status.json`、`post-crash.log`、`post-logcat.txt`、
`correctness/`、`installed-integer/fp/half/`、`initial-records-compressed/`。

若需回滚，用上方精确备份目录的 `libberberis_arm64.so`，核对旧库哈希后按 DEVICE.md
停止 session/container、替换库、重启并恢复运行属性；不清理应用数据。
