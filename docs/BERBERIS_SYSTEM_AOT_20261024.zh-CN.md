# Android ARM64 → LoongArch64：系统 AOT/JIT 集成

2026-10-24。源码位于开发机的 `~/aosp-la64/lineage-waydroid-23.2`。本轮在已有文件映射 AOT 核心之上完成系统服务、可选 fs-verity、SELinux 策略和包生命周期集成。实现使用项目自己的翻译器，没有引入 Apple 二进制或代码。

## 实际行为

| 情况 | 产物发布与执行 |
|---|---|
| 默认 `auto`，目标文件系统支持 fs-verity | 关闭写描述符后启用 SHA-256 fs-verity，发布只读产物；消费者检查受保护状态 |
| 内核未提供支持，或文件系统/分区没有启用支持 | 对 EOPNOTSUPP、ENOTTY、ENOSYS 回退到普通只读产物；AOT 和 JIT 均可继续使用 |
| 手动设置 `off` | 新产物跳过 fs-verity；已密封产物仍须通过保护状态检查 |
| 权限、完整性、参数或磁盘空间错误 | 拒绝该次发布，执行继续走 JIT；不把这些错误伪装成“不支持” |
| 服务不可用、产物缺失、不兼容或源文件变化 | 不等待编译完成，使用 JIT；后续请求/进程可消费新产物 |

系统配置：

```sh
setprop persist.berberis.aot_fs_verity off
setprop persist.berberis.aot_fs_verity auto
```

默认值为 `auto`，每次发布重新读取，不需要重启服务。开发测试可用进程环境变量 `BERBERIS_AOT_FS_VERITY=auto|off`。`persist.berberis.aot_system=0` 可关闭系统 AOT 查询和包清单同步；它不取消已经开始的编译任务。

探测针对实际输出文件，不依赖读取内核配置，也不修改分区特性。内核接口要求显式指定 Merkle 块大小；实现取页大小和文件系统块大小的较小值。接口约束参考 [Linux fs-verity 文档](https://docs.kernel.org/filesystems/fsverity.html#fs-ioc-enable-verity)。

## 模块边界

```mermaid
flowchart TD
    PM[PackageManager 包回调及用户事件] --> M[BerberisAotManager]
    M -->|完整 UID / 路径清单，只读 FD| B[系统 broker：berberis_aot]
    B -->|源文件及临时输出 FD| W[独立低权限编译进程]
    W --> B
    B --> V[可选 fs-verity / 只读权限 / 原子发布]
    V --> S[系统私有产物目录]
    R[应用翻译运行时] -->|源 FD / UID 认证| B
    B -->|只读产物 FD| R
    R --> A[按需 RX 映射 AOT 代码窗口]
    R -->|未命中或校验失败| J[JIT / 解释执行]
```

- **启动与服务**：`berberis_aot.rc` 在 `post-fs-data` 创建 `/data/misc/berberis-aot`，以 UID 1000 启动 broker；init 创建 `/dev/socket/berberis_aot` 并负责重启。服务只有 SETUID/SETGID capabilities。
- **编译隔离**：一个编译子进程处理一个任务，独立执行 `berberis_aot_worker`，UID/GID 65534；有效、允许、可继承、ambient capabilities 清零，no-new-privileges 开启，禁止 dump/core，CPU 预算 300 秒。边界是独立进程、描述符和 SELinux 域；没有新增 seccomp 过滤器。
- **消费者接口**：固定宽度 SOCK_SEQPACKET 协议，通过 SCM_RIGHTS 传递描述符。请求不含输出路径或进程指针；校验发送方 UID、安装归属、当前路径/inode 和源范围。应用只拿到只读产物 FD，不遍历仓库。服务响应最多等待 20 ms，编译在后台进行。系统仓库只接受系统指定的代码生成/HWCAP 配置，进程自定义实验配置回退到 JIT 或私有 AOT。待编译请求队列最多 1024 项，限制的是服务控制内存，并非 AOT 文件容量。
- **包生命周期**：无 UI 的系统常驻组件使用平台 `PackageMonitor` 回调，监听所有用户的包变化；用户事件采用运行时注册。JobScheduler 合并事件，启动、重启后重新同步，并每 15 分钟补偿核对。清单始终来自 PackageManager，不信任广播附带的路径。真实测试证明，单靠清单中的包广播接收器会被 Android 的后台广播策略跳过。
- **来源**：支持独立 ARM64 ELF、已解压的 native library，以及 APK 中未压缩且按 4 KiB 对齐的 ARM64 ELF 切片。后者无需解压；身份包含 APK inode、偏移和长度，摘要覆盖 ELF 切片。匿名/动态生成代码继续使用 JIT。
- **更新与回收**：更新后旧路径/inode 不再匹配，即使包回调尚未送达也不能复用；所有 UID/用户成员都移除后回收旧产物。卸载只 unlink 磁盘文件，不撤销仍在执行的进程映射。重启重新加载清单，并清理遗留临时文件和无来源产物。
- **SELinux**：新增 broker、worker、数据、socket 和配置属性类型；消费者仅允许只读映射，worker 不得打开或执行仓库文件。fs-verity ioctl 采用明确 allowxperm；对 `/vendor/app` 增加与编译职责对应的有限访问例外。平台原本禁止执行数据文件的敏感域、isolated app 和 SDK sandbox 保留 JIT 回退。

代码入口见 [AOT README](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/aot/README.md)、[系统服务](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/aot/system_service.cc)、[verity 策略](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/aot/verity.cc)、[包协调组件](../../lineage-waydroid-23.2/frameworks/libs/binary_translation/aot_manager/src/com/android/berberis/aot/AotApplication.java) 和 [SELinux 策略](../../lineage-waydroid-23.2/system/sepolicy/private/berberis_aot.te)。本轮增量为 [implementation.patch](../../logs/aot-system-20261024/implementation.patch)，以本轮开始时的工作区为基线，保留此前未提交修改。

## 验证证据

测试机器为 LoongArch64 AOSC 主机上的 Waydroid，4 KiB 页，内核 `7.1.13-aosc-main-4k`。候选文件放在独立测试目录；系统包和 init 用可撤销的单组件覆盖测试。测试 rc 使用独立服务名、候选路径和仓库；旧镜像没有新 SELinux 域，测试标签不能替代新策略的 Enforcing 验证。

| 验证 | 结果与证据 |
|---|---|
| C++、Java、完整 system/vendor 镜像 | 构建通过；`build-admission.log` 与 `build-package-monitor.log` |
| SELinux 编译、neverallow、文件/属性上下文、freeze、Treble/APEX 兼容性检查 | 通过；`build-5.log` / `build-final.log` |
| 最终原生完整套件 | 4,030 项中 4,026 通过，4 项按条件跳过；`final-native-tests.log` |
| 原有持久化 JIT 跨 exec | 单独运行通过，子进程命中 3 项且没有重新排队编译；`final-legacy-cross-exec.log` |
| AOT 跨 exec/ASLR、APK 切片实际执行、完整分析窗口失效、恢复快照、unlink 后执行 | 包含在完整套件中，通过 |
| 超过旧 64 MiB 限制 | 生成 68,159,000 字节代码、26,750 个单元、9 个窗口；执行末尾窗口，仅映射该窗口的 1,388,544 字节 |
| 普通 ext4 不支持 verity | 真机返回 EOPNOTSUPP(95)，仍发布普通产物；新进程命中 AOT 6 次并输出 AOTOK |
| 支持 verity | 独立 128 MiB 临时 ext4 镜像启用 verity；内核测量成功、写入被拒绝、AOT 执行成功 |
| 手动 off | 在同一个支持 verity 的临时文件系统上发布未密封产物，AOT 执行成功 |
| 受保护状态丢失 | 保留“已密封”标记却替换成普通文件，查询拒绝产物并成功回退 JIT |
| 服务鉴权与生命周期 | 不属于该来源的 UID 无 AOT 命中；非系统 UID 的清单控制请求被拒绝；共享 UID 成员增删、源更新、卸载清理、重启复用通过；`system-test-results.json` |
| 请求资源边界 | 1,100 个来源仅排队 1,024 个待编译任务；自定义参数请求回退 JIT，不创建共享配置变体 |
| 真实 PackageManager 生命周期 | 测试包按用户卸载/恢复安装、v1→v2 APK 更新、卸载都自动更新清单；init 杀进程重启后保留清单；`lifecycle-results.json` |

生命周期测试先把测试 APK 作为临时预装包引入，再执行按用户恢复安装和真实 APK 更新；未把受在线验证流程影响的首次普通 APK 安装宣称为通过。管理组件本身必须预装为平台签名的系统组件，不能当普通 APK 加入共享系统 UID。

最终运行库 SHA-256：`70e5f921fa0f534df13016aa3bde75bc8d23119d0159e4d918486efd2719e0f1`。最终管理组件 SHA-256：`3fb46085637464a9bfe01764dcaf9ea176af4b383c69fe3800213ae6d3b03611`。完整产物清单见 `final-artifacts.json`。

## 边界与部署状态

- 当前真机 SELinux 为 **Disabled**。已完成策略编译和静态兼容性检查，尚不能宣称在 Enforcing 设备上完成端到端验证。需要把新的平台策略与组件一起部署；只复制可执行文件到旧 Enforcing 镜像不足以使用新域。
- 当前宿主机 CONFIG_FS_VERITY=y，但根分区没有 verity 特性；因此实测覆盖了文件系统不支持与临时文件系统支持两条路径。没有另行启动 CONFIG_FS_VERITY=n 内核；ENOSYS/ENOTTY/EOPNOTSUPP 的兼容分支有单元覆盖。
- fs-verity 保障只读和读入完整性，来源信任来自系统服务、安装身份及 UID/SELinux 边界。禁用后不提供内核逐页 Merkle 校验。已映射页的后续损坏仍可能造成 SIGBUS，不承诺所有故障都能透明切回 JIT。
- 没有重新引入 64 MiB 的总 AOT 容量上限；8 MiB 只限制包清单控制消息。磁盘、虚拟地址和绑定元数据仍有限。磁盘压力 LRU、活动映射的安全回收、整应用性能与长期稳定性仍需后续工作。
- 全用户枚举和共享 UID 设计已实现；共享成员逻辑有服务层测试，本轮没有创建真实第二 Android 用户。采用存储路径 `/mnt/expand` 的包目前回退 JIT。
- 完整镜像已生成，未替换正在使用的 system/vendor 镜像对。现有部署库仍为 `5f5be52ae9d623f35d048dcbe7043b67b600808505aa0ddd25628cc0d7cc097b`。清理与恢复结果见 `cleanup-result.json`。

最终清理检查：185 个原有包及 UID 全部保留；临时系统组件、测试包、编译仓库和 loop 文件系统已移除。配置文件和已部署库的 SHA-256 未变，多窗口及 64 MiB/ahead=1/monitor=0 设置保留；宿主机没有重启，Waydroid 恢复 STOPPED。

权威日志及冻结产物：`/home/noctis/aosp-la64/logs/aot-system-20261024/`。`final-artifacts.tar.gz` 保存最终组件和策略，镜像本身保留在产品输出路径并记录 SHA-256。复现实机测试脚本位于 `tests/aot-system-20261024/`，需先准备独立候选目录和临时测试文件系统；不要直接在生产仓库运行测试。
