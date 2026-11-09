# Waydroid 系统 AOT/JIT 部署验证

2026-10-24，目标：Loongson 3A6000 宿主机 `192.168.5.57` 上的 Waydroid。
新版运行库、系统 broker、隔离 worker、包生命周期协调组件、权限清单和 init 服务已部署。
Waydroid 当前 RUNNING，启动完成，系统服务运行正常。未替换 system/vendor 镜像。

## 备份与保留

部署前先停止 Waydroid，备份原有全部 11 个 overlay、配置和 Android 系统元数据，
校验 SHA-256 与归档可读性，并下载本地副本。此备份用于组件回滚，**不是全部应用数据的完整镜像**。
应用目录和数据未清空、迁移或恢复覆盖；保留既有缓存、旧镜像和历史备份。

- 宿主机备份：`/var/lib/waydroid/deploy-backups/20261024-system-aot/`。
- 本地备份：本地 Mac 任务目录中的 backup/（宿主机另有原始备份），包含原始库、归档及配置/包清单记录；敏感备份目录权限 0700。
- 原有 185 个包及 UID 全部保留；只新增 `com.android.berberis.aot`（UID 1000）。
- `waydroid.cfg` 与 `waydroid_base.prop` 哈希不变，多窗口和原有 Berberis 属性保持。
- 原有 `code_cache_memory_mb=64`、`code_cache_install_ahead=1`、`fallback_monitor=0` 保留。
  64 MiB 是旧持久缓存的安装内存预算，不限制新文件映射 AOT 仓库总容量。
- 宿主机未重启。SELinux 全程保持 Disabled，没有切换安全模式、加载策略或修改分区特性。

见 [最终保留检查](../../logs/aot-deploy-20261024/evidence/final-check.json)。

## 安装内容与版本

通过现有 overlay 安装六个文件：

- `/system/lib64/libberberis_arm64.so`
- `/system/bin/berberis_aot`
- `/system/bin/berberis_aot_worker`
- `/system/priv-app/BerberisAotManager/BerberisAotManager.apk`
- `/system/etc/permissions/privapp-permissions-berberis-aot.xml`
- `/system/etc/init/berberis_aot.rc`

最终运行库 SHA-256：
`fb886824abb5ca6bd0edb98907e4c7686d56c9273f0817968202a75ff23c8cfb`。
原部署库 SHA-256：
`5f5be52ae9d623f35d048dcbe7043b67b600808505aa0ddd25628cc0d7cc097b`。
[组件清单](../../logs/aot-deploy-20261024/deployed-artifacts.json) 和 `deployed-artifacts.tar.gz` 冻结最终库、工具、管理组件及测试。
没有替换 SELinux 编译后策略；现有 Disabled Waydroid init 可启动这些服务。

`persist.berberis.aot_fs_verity` 保持未设置，使用源码默认 auto。
实际文件系统返回 EOPNOTSUPP（95）；产物以只读普通文件发布，AOT/JIT 正常运行。
这没有更改内核、文件系统特性或启动设置。SELinux 诊断仍为
`selinux=disabled scope=global policy=follow-system mode_change=never`。

## 本次发现并修复的接入缺陷

首轮部署发现服务能生成文件、私有执行测试能命中，但实际应用没有 AOT 映射。
原因是 libc fork 回调原先在首次使用持久缓存时才注册：Zygote 尚未翻译客体代码就派生应用时，
子进程保留父 PID，`TryMappedAot()` 的 PID 保护使其一直回退到 JIT。

已将同一套持久缓存/AOT fork 回调提前到运行库加载时注册，保留幂等注册、锁定顺序和
raw guest clone 的显式处理；没有删除 PID 保护，也没有对共享地址空间 clone 强行重置状态。
新增 fresh-exec → 首次缓存使用前 fork → 加载并执行 AOT 的回归测试。

- 原实现：子进程 AOT 查找失败，退出码 2；[失败证据](../../logs/aot-deploy-20261024/evidence/cold-fork-before-tests-regression.log)。
- 修复后：同一测试加载 AOT 并完成算术/PC 检验；[通过证据](../../logs/aot-deploy-20261024/evidence/fork-fixed-tests-regression.log)。
- [三文件补丁](../../logs/aot-deploy-20261024/fork-fix.patch) 包含实现、回归和运行时契约说明，基于本轮初始源码，保留既有未提交修改。

修复前的中间部署库和部署清单另存于宿主备份目录；最初旧库备份没有被覆盖。

## 验证结果

| 项目 | 结果与证据 |
| --- | --- |
| 完整原生回归 | 4,044 项中 4,039 通过，5 条件跳过，约 49 秒；[日志](../../logs/aot-deploy-20261024/evidence/fork-fixed-tests-full.log) |
| 旧持久缓存跨 exec | 单独通过；子进程 hits=3、queued=0；[日志](../../logs/aot-deploy-20261024/evidence/legacy-final-cross-exec.log) |
| 已安装运行库冷/暖执行 | 私有测试 broker 下冷进程 0 AOT 命中、暖进程 6 次命中，均输出 AOTOK；[结果](../../logs/aot-deploy-20261024/evidence/installed-smoke/system-test-results.json) |
| 生产系统服务 IPC | 已安装应用 UID 获得只读产物 FD，成功 RX 映射 274,432 字节；无授权 UID 被拒绝且未收到 FD；[结果](../../logs/aot-deploy-20261024/evidence/production-probe.json) |
| 服务隔离 | broker UID 1000、仅 SETUID/SETGID；worker UID 65534、能力集全零；均 NoNewPrivs=1 |
| 实际应用 AOT 映射 | QQ 主/服务进程与金铲铲主/服务进程，共 4 个应用进程出现 AOT RX 文件映射；[地址映射证据](../../logs/aot-deploy-20261024/evidence/live-aot-maps.json) |
| 应用启动 | YouTube 和金铲铲均 Status: ok；没有清除应用数据；[YouTube](../../logs/aot-deploy-20261024/evidence/youtube-launch.json)、[金铲铲](../../logs/aot-deploy-20261024/evidence/extracted-app-launch.json) |
| 包协调组件 | 已安装且 PERSISTENT；强制执行已注册周期任务，原子刷新 1,457 条来源记录，涉及 162 个 UID；[结果](../../logs/aot-deploy-20261024/evidence/manager-reconcile-check.json) |
| 系统状态 | boot_completed=1，broker=running，SELinux Disabled，崩溃缓冲区为空；[检查](../../logs/aot-deploy-20261024/evidence/final-check.json) |
| 构建 | 原生组件、测试、SELinux 静态检查与 systemimage/vendorimage 构建通过；最大并发 -j8 |

13:34:53 的仓库快照为 176 个产物、2,172,297,416 字节；磁盘可用 97,486,143,488 字节。
后台编译仍会增加产物。新版运行库的 build ID 变化会使旧 AOT 产物失效，服务按正常协调流程重建。
没有人工清空原有应用缓存。

5 项条件跳过包括性能合批基准、RegionBundleCallWorkload、旧缓存跨 exec、超过 64 MiB 压力项、
仅供父测试调用的 AOT 跨 exec 子入口。旧缓存跨 exec 已另测，AOT 跨 exec 父测试在完整套件中通过；
超过 64 MiB 压力项沿用上一轮结果，本轮未重复执行。

## 验证边界

- 本次确认了部署、正确性、系统服务与实际应用 AOT 映射，没有做整机或游戏性能对照；启动时间含后台重编译负载，不能作为加速比例。
- 当前 Native Bridge 对部分 APK 内库先解压到应用私有 cache 再加载。这些实际映射与系统包来源身份不同，仍可能走 JIT；YouTube 启动成功不等于其所有库命中 AOT。后续可补受信任的原始 APK 切片身份桥接，不能直接放宽任意应用缓存文件的系统来源验证。
- 本轮普通测试 APK 安装被现有 Play Protect 验证阻塞；已撤销本轮专属 session 322949893，测试包未安装、暂存文件已消失。没有关闭验证器或修改其他安装 session。包安装/升级/卸载全流程仍引用上一轮独立测试，本轮实测的是管理组件部署、来源核对及真实应用服务访问。
- 未切换到 Permissive/Enforcing，不能声称完成这些模式下的服务域转换端到端测试。
- 当前没有按磁盘压力自动淘汰产物的策略；文件映射去除了旧安装内存总额限制，但磁盘与地址空间仍是实际资源约束。

## 回滚

以下命令在龙芯宿主机执行。先停止 noctis 的 Waydroid 会话，再以 root 运行备份中的脚本：

```sh
runuser -u noctis -- env XDG_RUNTIME_DIR=/run/user/1000 \
  DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus waydroid session stop
python3 /var/lib/waydroid/deploy-backups/20261024-system-aot/rollback.py
runuser -u noctis -- env XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 \
  DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus waydroid show-full-ui
```

[回滚脚本](../../logs/aot-deploy-20261024/rollback.py) 校验当前文件，恢复原库并移除本次新增的五个 overlay 文件；
保留应用数据、新 AOT 仓库、旧缓存及所有备份。不要把系统元数据归档直接覆盖到运行中的数据树。
已做静态审阅与语法检查，未为验证脚本而再次回滚正在工作的部署。

开发机完整记录位于 `~/aosp-la64/logs/aot-deploy-20261024/`。
源码和集成文档已更新，未提交或推送。最终以本报告与最新设备记录为准；同日较早报告中的“未部署”是历史状态。
