# 2026-11-21 15:55 部署（用户批准）

## 部署了什么

- **库**：`libberberis_arm64.so` `dadb8988`，对应 Berberis `40fba234`。相对上次部署的 `ada77d75`（`e6eeb75a`），新增了：
  - P1.1/P1.2：`3cd6f54e`、`290a2ca5`、`d96dca75`，函数级多入口单元和 AOT v2 格式；
  - `bda2b945`：线性时间校验，生成代码逐位相同；
  - `c77ea352`：代码膨胀诊断；
  - `f8766bbc`：P1.3，按 profile 选函数；
  - `b0aabc7c`：v2 编译预算；
  - `40fba234`：overlay 文件身份，`berberis.overlay_identity` 默认开。
- **配置**：在 `waydroid.cfg` 和 `waydroid_base.prop` 里新增 `berberis.aot_function_units = 1` 和 `berberis.aot_profile_units = 1`，持久开关共 27 个。

## 脚本

| 文件 | 用途 |
|---|---|
| `deploy-aot-v2.sh` | 在 home-x64 上运行。校验库的哈希；以 noctis 身份停止会话；调用 root 部分；再以 noctis 身份启动会话并做检查 |
| `deploy-root-aot-v2.sh` | 在设备上以 root 运行。备份库和两份配置，换库，调用 `persist-aot-v2.py` |
| `persist-aot-v2.py` | 新增两个开关。配置另外备份到 `-aot-v2-switches`，并校验只多了这两个键 |
| `deploy.log` | 部署输出 |

## 结果

- **备份**：
  - `/var/lib/waydroid/deploy-backups/20261121-155513-aot-v2/`：旧库 `ada77d75`，以及改动前的两份配置；
  - `/var/lib/waydroid/deploy-backups/20261121-155513-aot-v2-switches/`。
- **启动检查**：
  - 部署前前台是桌面；
  - 启动用了 77 秒；
  - 容器里 `/system/lib64/libberberis_arm64.so` 的哈希是 `dadb8988`；
  - 两个开关都读回 1；`berberis_aot` 在运行；crash 缓冲区为空。
- **AOT 重建**：
  - 系统 AOT 按 v2 重建，selected 模式，覆盖原神和 B 站，4 个 worker；
  - worker 命令行有 13 个参数，最后一个是 `-`，表示没有 profile；
  - 3 分钟内发布了 34 个产物，共 322 MB；
  - 原神的 `libyuanshen.so` 要等游玩后 profile 攒到 1024 个偏移才会编译。
- **回滚**：以 noctis 身份停止会话，从 `20261121-155513-aot-v2/` 恢复库和两份配置。旧库会忽略这两个新开关；它的 AOT key 不同，所以存储会再重建一次。
