# ARM64 → LA64 文件映射 AOT/JIT 实现与验证

日期：2026-10-23。实现已写入远端实际 Berberis 工作树，未提交、未推送、未部署系统库。

本轮实现的是可运行的核心链路：独立进程从 ELF 快照编译 → 原子发布只读 AOT 文件 → 运行时按需映射代码窗口、绑定进程地址 → 通过原有分发表发布 → 未命中或不兼容时继续 JIT/解释执行。全部为本项目自身实现，没有复制 Apple 代码，也不声称完整复现 Rosetta 的闭源实现。

## 代码与结构

远端源码：`/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation`。

- `lite_translator/.../guest_code_view.h`：不可变指令视图，将 ELF 虚拟地址与读取字节的位置分开；LA64 的分析、解码和生成统一使用该入口。
- `lite_codegen_options.h`、`runtime_image_identity.h`：AOT 与既有持久缓存共用配置字段序列、运行时 build ID 和 helper 地址归属检查，避免后续新增选项遗漏兼容性校验。
- `runtime/arm64/aot/compiler.cc`：从 ELF 入口、函数符号和显式入口发现控制流，调用现有 Lite/IR 后端生成独立单元，保留可支持的前缀。
- `aot/format.*`：64 位文件索引、多个寻址窗口、符号引用、恢复位置、完整源分析窗口及校验信息。
- `aot/loader.cc`：文件 RX 代码映射与匿名私有 RW 绑定表；代码不复制到 JIT CodePool，仅注册故障恢复关系。
- `aot/runtime.cc`：文件映射身份校验、按需查找、epoch 检查、fork 保护，接入已有翻译所有权和失效协议。
- `aot/service.cc`、`berberis_aot`：同 UID 编译服务、描述符传递、独立 worker、原子发布、单实例锁和残留 socket 重启处理。
- `aot/mapped_aot_test.cc`：地址重定位、跨 exec、源代码变化、损坏输入、分析窗口失效、实际访存故障恢复及 >64 MiB 产物测试。

原有 JIT/解释器、旧缓存及其配置保留。AOT 命中不消耗旧缓存的累计预安装预算；两条路径的容量管理互不捆绑。

## 不再被累计 64 MiB 卡住的证据

实际生成机器码 **68,159,000 字节（约 65.00 MiB）**，包含 **26,750 个翻译单元、9 个代码窗口**。执行最后一个窗口成功；当时仅映射 **1,388,544 字节（约 1.32 MiB）** 的 AOT 可执行代码窗口，前面的窗口无需先安装。

这不是给旧上限改一个更大的数字，也不是仅把稀疏文件填大。测试逐一调用编译后端生成真实代码，并在末尾单元执行访存指令验证结果。

默认 8 MiB 是单个寻址窗口的组织粒度，窗口满了继续创建下一个；没有累计 64 MiB 的安装停止条件。实际仍受磁盘、虚拟地址空间、可用内存和操作系统映射资源约束。已绑定表项和恢复元数据会占用私有内存；本轮没有实现安全卸载执行中的映射或磁盘 GC。

证据：[完整回归日志](/home/noctis/aosp-la64/logs/aot-mapped-20261023/full-tests.log)、[早期独立压力测试](/home/noctis/aosp-la64/logs/aot-mapped-20261023/aot-tests-stress.log)。

## 验证结果

| 检查 | 本轮结果 |
| --- | --- |
| LA64 运行时、编译工具、测试程序与 runner 构建 | 通过 |
| `m nothing` | 通过 |
| `systemimage`、`vendorimage` 构建 | 通过，镜像未安装 |
| 完整设备回归 | 4,023 项中的 4,019 项通过、4 项有意跳过 |
| 新 AOT 测试 | 9 项通过，包含 >64 MiB 压力测试；跨 exec 子测试由父测试实际执行并通过 |
| 旧持久缓存独立跨 exec | 父进程写入 3 条；子进程 3 次命中、0 条重新编译入队，通过 |
| 候选共享库运行 ARM64 ELF | 正确输出 `AOTOK`，覆盖嵌套调用、栈保存/恢复、返回、分支及系统调用 |
| 非 root（UID 2000）服务冷运行 | 正确输出，0 次 AOT 命中，服务异步生成产物 |
| 非 root 服务后续进程 | 正确输出，6 次 AOT 命中 |
| 服务重复启动/残留 socket 重启 | 拒绝重复实例；停止后可重启 |
| 配置不匹配、服务不可用 | 正确输出，0 次 AOT 命中，JIT 回退正常 |
| 私有候选与构建产物 SHA-256 | 一致 |
| 工作树保护 | 原有 117 项 dirty/untracked 状态已冻结；8 个既有文件的修改均属于本任务，无额外源文件修改 |

4 个默认跳过项为两个旧的显式性能测试、旧跨 exec 入口、新跨 exec 子入口。两个跨 exec 均已在各自正确的调用方式下单独通过。

旧跨 exec 的首次测试因为测试脚本把私有缓存目录创建成了 0755，被原有权限校验拒绝；改用新的 0700 测试目录后通过。没有因此放宽产品代码的校验。保留失败日志，便于解释验证过程。

进一步证据：[服务验证](/home/noctis/aosp-la64/logs/aot-mapped-20261023/service-validation.json)、[旧缓存跨 exec](/home/noctis/aosp-la64/logs/aot-mapped-20261023/legacy-cross-exec-final.log)、[构建产物身份](/home/noctis/aosp-la64/logs/aot-mapped-20261023/candidate-identities.json)、[产品构建](/home/noctis/aosp-la64/logs/aot-mapped-20261023/product-build.log)。

## 使用与交付位置

详细接口、格式、fork/失效约束与启动方法见源码 [README](/home/noctis/aosp-la64/lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/aot/README.md)。

编译工具必须和消费者使用同一份候选 `libberberis_arm64.so`。服务使用与消费者相同的 UID、权限为 0700 的专用目录：

```text
berberis_aot serve /absolute/private/store
berberis_aot compile /absolute/input.so /absolute/private/store [ELF_ENTRY_VADDR ...]
```

消费者在启动前设置 `BERBERIS_AOT_DIR=/absolute/private/store`；可用 `BERBERIS_AOT_DIAGNOSTICS=1` 观察命中。运行模式为 `BERBERIS_MODE=lite-translate-or-interpret`。服务会自动接收消费者的实际编译配置；手动编译默认开启整数 IR 和前向连接。测试时可以关闭旧缓存以隔离验证。

- 本轮增量：[implementation.patch](/home/noctis/aosp-la64/logs/aot-mapped-20261023/implementation.patch)，只适用于本轮冻结的原工作树，不能假定可直接应用到干净 HEAD。
- 本轮源文件：[implementation-source-delta.tar.gz](/home/noctis/aosp-la64/logs/aot-mapped-20261023/implementation-source-delta.tar.gz)。
- 远端冻结候选：`/home/noctis/aosp-la64/logs/aot-mapped-20261023/candidate-final/`。
- 远端日志：`/home/noctis/aosp-la64/logs/aot-mapped-20261023/`。
- 设备私有候选：`/data/local/tmp/aot-mapped-20261023/`。

候选库 SHA-256：`8b33cd8dd9c599e0a00c3bd1f37d79713cd44df14dbfc103e08d34c79c11d8a0`。
Build ID：`f7fbb98c68ce2308ddd583cc4e6a32ff`。

系统中原库仍为 `5f5be52ae9d623f35d048dcbe7043b67b600808505aa0ddd25628cc0d7cc097b`。64 MiB/ahead=1/monitor=0 的既有属性保持。测试服务均已停止；测试结束后恢复设备原先的停止状态。没有替换系统库或镜像，没有清理应用数据、缓存或历史备份。

## 尚未交付的系统集成

这是一版经过设备验证、默认关闭的核心实现，不能等同于完整的 Apple 平台方案。

1. 当前服务和存储按 UID 隔离；尚未接入 Android 的系统级 init 服务、包安装/更新/卸载事件、跨应用共享仓库及 SELinux 策略。测试设备 SELinux 为 Disabled，因此不宣称已通过 enforcing 环境验证。
2. 当前输入为独立 ARM64 ELF；APK 中直接映射的内嵌 ELF、匿名/解密代码及未知间接入口仍走 JIT。调用方可给出显式 ELF 入口扩展覆盖率。
3. 格式绑定精确运行时 build ID；更换运行时会失效重建，还没有跨版本稳定的 helper ABI。
4. 校验和与只读权限不等于 fs-verity 或签名认证；尚未实现系统级可信产物认证、磁盘配额回收及安全执行映射卸载。
5. 本轮 AOT 单元独立入口，没有把整个模块变成跨函数共享寄存器状态的大图。未宣称实现 Rosetta 的全部 flags/调用返回优化，也没有测量整款应用的启动时间或帧率收益。
