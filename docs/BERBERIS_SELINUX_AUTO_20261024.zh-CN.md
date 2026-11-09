# SELinux 自动适配：实现与验证

2026-10-24。已在开发机 `~/aosp-la64/lineage-waydroid-23.2` 完成源码实现与构建。
此次更新基于上一轮系统 AOT/JIT 集成，新增状态检测、日志和测试；未正式部署新库或镜像。

## 行为

| 可观察到的状态 | 行为 |
| --- | --- |
| Disabled | AOT/JIT 正常运行，保留 UID、目录/文件权限、来源与产物校验 |
| Permissive | AOT/JIT 正常运行，系统按自身模式记录策略违规 |
| Enforcing | 遵守当前平台策略；系统拒绝 AOT 访问或映射时回到允许的 JIT 路径 |
| Unknown | 如实记录无法判定的原因；继续执行既有检查，由内核裁决访问 |

这是默认的自动适配，不需要增加 `selinux=auto` 属性。没有 `selinux=off` 绕过开关，
不会执行 setenforce、加载/改写策略、重标记当前进程或修改宿主机启动设置。
fs-verity 的 auto/off 设置保持独立。Unknown 不等于 Disabled，Enforcing 也不是对
每个进程域都在强制执行的保证；日志明确标记 `scope=global`。

## 代码接入

- [selinux.h](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/aot/selinux.h) 和
  [selinux.cc](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/aot/selinux.cc)：独立、只读的检测与日志组件，不增加 libselinux 动态依赖。
- 读取 `/sys/fs/selinux/enforce`，兼容 `/selinux/enforce`，校验实际文件系统类型并严格解析 0/1。
  接口缺失时，再读取并验证 procfs 上的 `/proc/filesystems`；只有确认没有 selinuxfs 才报 Disabled。
  接口被隐藏、权限不足、I/O 错误或内容异常均报 Unknown，不把这些错误当成“系统未启用”。
- broker、worker、私有服务和离线编译器启动时记录状态；消费者每进程记录一次，支持的 fork 路径会重新记录。
  检测不参与访问授权，不在每个翻译块上重复查询内核。
- 系统连接、源文件/私有产物打开、索引和机器码窗口映射遇到 EACCES/EPERM 时记录操作、errno 和 JIT 回退。
  每进程每种操作最多记录一次，诊断保留调用方 errno。不会把 DAC、noexec 或其他访问拒绝冒充 SELinux AVC。
- [SELinux 策略](../../lineage-waydroid-23.2/system/sepolicy/private/berberis_aot.te) 只给 broker/worker 增加必要的只读状态查询权限；
  不为了诊断扩大应用权限。
- [selinux_test.cc](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/aot/selinux_test.cc) 加入既有原生测试模块；
  `runtime/arm64/TEST_MAPPING` 已包含该模块，无需重复注册。

新命令（使用新版候选库/镜像时）：

```sh
berberis_aot selinux-status
```

实际输出示例：

```text
berberis-aot: selinux=disabled scope=global policy=follow-system mode_change=never role=probe detect_errno=0
```

来自真实 noexec 拒绝测试的记录：

```text
berberis-aot: selinux=disabled scope=global policy=follow-system mode_change=never role=consumer detect_errno=0 operation=code-map errno=1 fallback=jit cause=access-denied
```

同次执行仍输出 `AOTOK`。日志写入 logcat（tag 为 `berberis`）；服务、CLI 和访问拒绝也写入 stderr。

## 验证结果

| 检查 | 结果与证据 |
| --- | --- |
| 13 项新状态/日志测试，两轮随机顺序 | 全部通过；`selinux-unit-tests.log` |
| Disabled、Permissive、Enforcing、Unknown 分类 | 单元测试模拟只读探测结果，覆盖隐藏挂载、权限/I/O/解析失败、模式变化及 errno 保留 |
| 完整原生回归 | 4,043 项中 4,038 通过、5 按条件跳过，约 47 秒；`full-native-tests.log` |
| 原有持久缓存跨 exec | 单独通过，子进程命中 3 项、重新排队 0；`legacy-cross-exec.log` |
| 真机 Disabled 状态 | UID 0/1000/2000/65534 查询一致；冷进程 JIT、暖进程 6 次 AOT 命中，均输出 AOTOK |
| 真机 Unknown 状态 | 仅在测试子进程的私有挂载命名空间遮蔽查询接口；冷进程 JIT、暖进程 6 次 AOT 命中，均成功 |
| 真实连接权限拒绝 | 私有 socket 父目录不可遍历；记录 1 次拒绝，JIT 正确；恢复权限后新进程重新命中 AOT |
| 真实可执行映射拒绝 | 独立临时 noexec tmpfs 上的 AOT 产物被内核拒绝执行；记录 1 次拒绝，JIT 正确 |
| 日志接入 | logcat 中确认 broker/worker/consumer 和 Unknown 状态；`selinux-logcat.txt` |
| 构建与策略检查 | 原生组件、SELinux policy/neverallow/context/Treble 等静态检查、systemimage/vendorimage 构建通过 |

完整回归中按条件跳过的 5 项为性能合批基准、RegionBundleCallWorkload、持久缓存跨 exec、
超过 64 MiB 产物压力测试及仅供父测试调用的 AOT 跨 exec 子入口。持久缓存跨 exec 已另行执行；
AOT 跨 exec 父测试在完整回归中通过。本轮没有重做超过 64 MiB 的压力测试，上一轮结果保留。

[真机流程脚本](../../logs/selinux-auto-20261024/device-tests.py) 和 [结构化结果](../../logs/selinux-auto-20261024/system-test-results.json) 保留完整证据。
前两次测试脚本分别遇到 Android toybox 的挂载命令语法差异，以及字符设备不能按预期作为文件绑定源；
修正为私有命名空间内的普通文件遮蔽后全部通过，候选源码未因此改动。初始失败记录保留在 attempt-1/2。

## 产物和状态

本轮 [11 文件增量](../../logs/selinux-auto-20261024/implementation.patch) 以本轮开始时的工作树为基线，保留原有未提交修改；未提交或推送。
完整 [源码说明](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/aot/README.md) 已更新。
候选库 SHA-256：`ac9e2e03f544d1dc1865c133c7a295b8452cba349da6ce01126396df55f3367a`。
[产物清单](../../logs/selinux-auto-20261024/final-artifacts.json) 包含库、测试、系统组件、编译后策略及镜像哈希；
`final-artifacts.tar.gz` 冻结组件，未打包体积较大的 system/vendor 镜像。

源码和记录同时保存在开发机 `~/aosp-la64/logs/selinux-auto-20261024/`。
设备私有候选目录为 `/data/local/tmp/selinux-auto-20261024/candidate/`。
已部署库仍为 `5f5be52ae9d623f35d048dcbe7043b67b600808505aa0ddd25628cc0d7cc097b`。

测试专用服务、源文件、编译仓库和挂载均已清理；185 个原有包及 UID 保留，配置和已部署库哈希不变。
多窗口、64 MiB/ahead=1/monitor=0 设置保持，宿主机未重启，Waydroid 恢复 STOPPED。
[清理与保留检查](../../logs/selinux-auto-20261024/cleanup-result.json) 已保存；没有修改 SELinux 安全模式。

**验证边界：宿主机实际为 Disabled。Permissive/Enforcing 的检测逻辑有单元测试，平台策略已编译检查，
但本轮没有切换安全模式，因此不能声称完成 Enforcing 环境下的服务域转换和端到端运行验证。**
