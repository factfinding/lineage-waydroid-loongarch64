# 2026-11-21 17:09 部署（用户批准）

## 部署了什么

- **库**：`libberberis_arm64.so` `5d66eb0e`，对应 Berberis `93cafb5e`。相对 15:55 部署的 `dadb8988`，新增了四个修复：
  - `4e366e86`：函数级单元里离起点很远的运行时操作导致编译器 abort，原神的 `libthemis.so` 因此失败；
  - `8acb3807`：`PreserveRegister` 加了索引，生成的代码逐位相同。B 站的 `libijkffext.so` 编译从 237 秒降到 57 秒；
  - `a0bbe057`：`ctl status` 新增 `profile_waiting`；
  - `0dca2ca0`：只更正了注释；
  - `93cafb5e`：`exit()` 时翻译路径上的状态永不析构，修复 FORTIFY destroyed mutex。
- **waydroid-desktop 0.6.1**（`da095a6`）：翻译缓存页面显示"等待 profile N"。用 `apt-get install` 安装本地 deb，sha 为 `71841671`。
- **开关**：不变，仍是 27 个持久开关。

## 文件

| 文件 | 说明 |
|---|---|
| `deploy-fixes.sh LIB_SHA` | 在 home-x64 上运行 |
| `deploy-root-fixes.sh` | 在设备上以 root 运行：备份库和两份配置，然后换库 |
| `deploy.log` | 部署输出。`tee` 启动时日志目录还没有建好，所以这份是从终端输出补存的 |

## 结果

- **备份**：`/var/lib/waydroid/deploy-backups/20261121-170939-aot-fixes/`，里面是旧库 `dadb8988` 和两份配置。
- **检查**：
  - 部署前前台是桌面，AOT 队列已空，117 个产物；
  - 启动用了 86 秒；
  - 容器里 `/system/lib64/libberberis_arm64.so` 的哈希是 `5d66eb0e`；
  - 开关读回正常，`berberis_aot` 在运行，crash 缓冲区为空；
  - `dpkg` 显示 waydroid-desktop 0.6.1。
- **AOT 重建**：库换了，AOT 按新库重新编译。
  - 原神：37 个任务 = 7 个已发布 + 29 个排队 + 1 个等待 profile，计数对得上了；
  - B 站：84 个任务 = 12 个已发布 + 72 个排队。
- **回滚**：以 noctis 身份停止会话，从上面的备份恢复库。桌面应用可以用 `apt-get install` 装回 0.6.0 的 deb。
