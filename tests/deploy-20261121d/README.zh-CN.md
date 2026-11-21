# 2026-11-21 19:43 部署（用户批准）

## 部署了什么

- **库**：`libberberis_arm64.so` `eeb96a29`，对应 Berberis `bc7a3137`。相对 18:29 部署的 `409f6691`，多了三项：
  - `26291ac1`：持久 JIT 缓存启动时删除其他运行时版本留下的分片和历史文件。以前换库后旧文件会一直留着，只能手动清理。
  - `34a03d2c`：`berberis.aot_compile_threads`（1–8，默认 4，未设置）。系统 worker 用多个线程编译一个版本 2 产物，产物和线程数无关、逐字节相同。原神的 `libgmesdk.so` 用 4 线程从 17.4 秒降到 7.8 秒。和顺序编译的产物相比，代码多 0.07%–0.13%。证据见 `../aot-threads-20261121/`。
  - `bc7a3137`：`ctl status` 里正在编译任务的 CPU 时间改为读取进程 CPU 时钟。容器的 /proc 是 `hidepid=invisible`，broker 不在 readproc 组，读不到以 nobody 运行的 worker 的 `/proc/PID/stat`，所以以前一直显示 0。
- **waydroid-desktop 0.6.2**（`50257ab`）：翻译缓存页面上，正在编译的任务显示已运行时间、CPU 时间和上限，单位是分钟和小时。
- **开关**：不变，仍是 27 个常驻开关。

## 文件

| 文件 | 说明 |
|---|---|
| `deploy.sh LIB_SHA NAME` | 换库并安装 desktop 0.6.2；root 部分复用 `../deploy-20261121b/deploy-root-fixes.sh` |
| `deploy.log` | 部署输出 |

## 结果

- **备份**：`/var/lib/waydroid/deploy-backups/20261121-194304-aot-threads/`，内容是旧库 `409f6691` 和两份配置。
- **启动检查**：启动 89 秒；容器内的库哈希是 `eeb96a29`；开关读回正常；`berberis_aot` 在运行；crash 缓冲区为空；desktop 0.6.2 安装成功。
- **AOT 重建**：换了库，所有产物都要重新编译。4 个 worker 各用 4 个线程。status 报告的 CPU 时间和 `ps` 一致，例如 `libijkffmpeg.so` 已运行 140 秒、CPU 93 秒。
- **回滚**：以 noctis 身份停止会话，从上面的备份恢复库；desktop 用 0.6.1 的 deb 重装。
