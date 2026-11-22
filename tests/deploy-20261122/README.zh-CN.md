# 2026-11-22 13:30 部署（用户批准）

## 部署了什么

- **库**：`libberberis_arm64.so` `8968949d`，对应 Berberis `f234193a`。相对 11-21 19:43 部署的 `eeb96a29`，多了：
  - `634b90d7` 数据驱动的恢复（`berberis.data_recovery`）：有两个以上只在出错时用到的恢复点的代码对象，改用紧凑的恢复表，不再为每个点生成恢复桩。产物和代码池小约三分之一，内核基准持平。见 `../data-recovery-20261121/`。
  - 第二档 P1.4，见 `../p14-20261121/`：
    - `db2650f0`：v2 AOT 的函数窗口截断到 FDE 范围，PLT 不再并进前一个函数的单元；
    - `6c5e3bd4`、`467560b8`：`berberis.home_values`，以及家相等值合并组的溢出顺序；
    - `5db558b7`：`berberis.home_residency`；
    - `bfec0cf7`：`berberis.call_return_frequency`。
  - `f234193a`：客户机系统库进系统 AOT，见 `../system-libs-20261122/`。
- **waydroid-desktop 0.7.0**（`4c93604`）：翻译缓存页显示系统库的编译进度、大小和失败，可以开关和重新编译。
- **开关**：`berberis.data_recovery`、`berberis.home_values`、`berberis.home_residency`、`berberis.call_return_frequency` 设为 1，写进 `waydroid.cfg` 的 [properties] 和 `waydroid_base.prop`，常驻开关从 27 个变成 31 个。

内核基准（P1.4 验收）：四个开关都开时，v2 AOT 单元相对不开这些开关的 JIT 热区域为 0.981 / 0.977 / 0.998（部署前的单元是 1.044）；JIT 热区域本身为 0.975 / 0.974 / 0.981。

## 文件

| 文件 | 说明 |
|---|---|
| `deploy.sh LIB_SHA` | 开发机上运行：换库、写开关、启动后检查、安装 desktop 0.7.0 |
| `deploy-root.sh` | 设备上以 root 运行：备份库和配置，换库，运行 `persist-p14-switches.py` |
| `persist-p14-switches.py` | 只追加四个开关，校验其余内容不变，另存一份配置备份和 `changes.json` |
| `deploy.log` | 部署输出 |

## 结果

- **部署前**：前台是桌面，没有系统 AOT 任务在运行；四个开关都不在配置里。
- **备份**：
  - `/var/lib/waydroid/deploy-backups/20261122-133045-p14-syslibs/`：旧库 `eeb96a29` 和两份配置；
  - `20261122-133046-p14-switches/`：两份配置和 `changes.json`。
- **启动检查**：启动 89 秒；容器内的库是 `8968949d`；四个开关读回 1；`berberis_aot` 在运行；crash 缓冲区为空；desktop 0.7.0 安装成功。
- **AOT 重建**：换了库，所有产物都要重编。系统库排在最前，30 秒后已发布 59 个里的 14 个；4 个 worker 在跑，优先队列 127 个（系统库加上选中的原神和 B 站）。
- **回滚**：以 noctis 停止会话，从 `20261122-133045-p14-syslibs/` 恢复库和两份配置；desktop 用 0.6.2 的 deb 重装。
