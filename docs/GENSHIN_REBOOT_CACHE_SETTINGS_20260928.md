# 原神重启后卡顿与设备启动配置（2026-09-28）

截至 2026-09-28T11:19:06+08:00。已确认宿主重启后设备缓存配置从 64 MiB / ahead=1 回到了
16 MiB / ahead=0。用户要求将 64 MiB 和提前安装默认开启，已更新本机启动配置及运行属性，
回退监控继续关闭。**未做重启后同场景 A/B，不能宣称已经消除持续卡顿。**

## 参数回落原因与处理

设备宿主 boot ID 为 `4e694abe-6228-48c6-a690-9b0c80a2add3`，此前为 b1822023-e5d2-40d6-9801-4422932606ec。
当前库仍是 `7f81c317c9dd10b93885b3c19d69a5290889f69081be194863034210cc9e0e06`，不是库被回滚。
`/var/lib/waydroid/waydroid.cfg` 的 `[properties]` 仍写 memory=16，并且没有 install_ahead；
`waydroid_base.prop` 和会话生成的 `waydroid.prop` 同样如此。
此前只恢复临时 setprop，宿主/容器重启后被旧启动配置替代。

11:13:26 恢复运行属性；2026-09-28T11:16:46.294936+08:00 备份后只调整以下四个启动值：

| 属性 | 默认值 |
| --- | --- |
| berberis.code_cache_memory_mb | 64 |
| berberis.code_cache_install_ahead | 1 |
| berberis.fallback_monitor | 0 |
| berberis.region_bundles | 1 |

cache/prewarm/IR=1、disk=128、lite-translate-or-interpret 保持。
同时更新 `waydroid.cfg` 与 **已有的 `waydroid_base.prop`**：本机 Waydroid 的
`helpers/lxc.py:make_base_props` 在初始化/升级读取 cfg；普通会话的
`helpers/images.py:make_prop` 从 base 生成启动属性。因此只改 cfg 不足以覆盖下次普通启动。
解析校验两文件中除上述四项外所有配置值相同，文件权限和所有者保持。
当前 Android 属性与两份启动配置全部吻合。该选择是本机部署默认，未修改通用 C++ 默认或重建库。

缓存对象在进程初始化时保存选项，修改属性不会改变既有原神进程的 16 MiB/ahead=0。
检查期间原主进程 6619（Android 2582，starttime=324697）已结束；截至最终检查没有原神主进程，
仅曾观察到 pushservice。没有由本轮工具停止或重启游戏/Waydroid，也没有根据空 crash buffer
推断该退出的具体原因。下次启动原神将读取 64 MiB/ahead=1；尚未验证新进程的改善幅度。

## 场景内负载证据

用户确认进入场景后持续卡顿。11:11:05 开始，31.12 秒遥测与 30 秒 99 Hz 用户态 cycles
采样；截图为蒙德城内。精确库 ELF 符号、映射 inode、进程身份、缓存结构反汇编已核对；
读取 `/proc/PID/mem` 不暂停进程、不调用目标函数。采样时监控关闭，独立 JIT 回退计数仍可读取。

- JIT fallback 累计及窗口增量均为 **0**；普通冷入口解释增加 14,037，区域安装增加 2,257。
  不能把普通冷执行称为缺失指令，也不能从 0 回退推导无其他 CPU 瓶颈。
- 缓存池实际上限 16 MiB，驻留已接近上限；ahead=0，预安装记录为 0。
  窗口内持久缓存 hits=101、misses=2,816，等待超时 776 次；这些不是热 JIT 执行命中率。
- 原神合计约 401% CPU（100% 为一个逻辑 CPU）。UnityMain 77.9%、NativeThread 63.1%、
  berberis-cache 56.2%、UnityGfxDeviceW 45.7%。UnityMain 用户态样本约 90.8% 执行已生成代码；
  全进程约 71.9% 在生成代码，不能误称这些时间为编译。
- 原神整体 write_bytes 增加 1,047,265,280 字节，约 32.09 MiB/s。后续独立 10.12 秒
  逐线程窗口确认 berberis-cache 写入 108,199,936 字节，约 10.20 MiB/s；两窗口速率不可混用。
- 缓存线程用户态样本约 63.7% libc、25.1% libcrypto、10.2% Berberis；包括 Persist、
  摘要计算及文件处理。源码 Persist 对每批记录复制旧分片、写替代文件并同步，存在写放大。
- GPU 后续累计 gfx engine 约 7.18%，没有持续 GPU 满载的证据；主窗口 memory PSI 较低。
- SurfaceFlinger 的实际 present 列均为 -1，不能报告实际显示 FPS。两份短历史的 ready
  频率约 22.90/23.21 次每秒，中位 ready 间隔约 42.3/42.8 ms；只说明帧就绪节奏。

结论：参数回落是已确认的重启差异，缓存等待和后台写放大是明确负担；游戏主线程执行生成代码
仍是重要负载。恢复参数是否足以解决用户感知的卡顿需要下次启动后的同场景对照，不能排除
其他翻译执行瓶颈，也没有完成新旧库 A/B。回退监控关闭不是新增回退的证据。

## 验证、回滚与证据

最终配置/运行属性一致，库哈希不变，crash buffer 为空。未清理缓存、数据、记录或旧备份。
备份目录 `/var/lib/waydroid/deploy-backups/20260928-111646-cache-settings/`，包含 `waydroid.cfg.before`、`waydroid_base.prop.before` 及
`changes.json`；两份原文件已下载并核对 SHA。回滚启动配置时恢复这两个精确文件，再在
下次会话读取；这与 Berberis 库回滚独立。本轮没有执行重启/回滚。

证据：`logs/genshin-reboot-lag-20260928/` 的 before/perf 与遥测、thread-io-gpu-frames.json、
frame-ready-summary.json、restored-properties.json、persistent-settings.json、config-backup/、
final-state.json。执行脚本 persist-cache-settings.py 和 verify-settings.py 保留在同目录。
