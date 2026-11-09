# 原神 FMA 译码回归修复与部署（2026-09-26）

**已于 08:33:28 CST 部署，08:36 完成部署后验证。** 本次只更新
`libberberis_arm64.so` overlay。SHA-256
`6cf920ae5ae235f67264cd379bc044a9a0bd38b782ecfadd6b8be00943e08eb1`，
build ID `a31d93ad28b134ef3a1210392c13c2ae`。

## 修复内容

9 月 25 日 23:40 原神记录了 71 个 FMADD S 编码，其中 69 个实际解释，累计
15,599,389 次。它们的加数寄存器均为 S29。上一批新增 SQSHL/UQSHL immediate
识别忽略了标量 SIMD 的 bit 30 约束，误拦这些指令，然后提前返回翻译失败，
无法到达已有的 scalar FMA 实现。

- 翻译和 SIMD 寄存器缓存分析共用完整合法形状检查，区分向量、标量和未分配的
  Q=0/64-bit lane 形式。71 个已观察编码全部恢复 JIT；同样覆盖 D/FNMADD 的潜在碰撞。
- 保留原有写穿规则。scalar FMA 的部分写入仍排除在可缓存目的寄存器之外；不能只改
  dispatch 而保留错误的缓存分类。没有改变 GPR/LSX 保留寄存器和运行时 ABI。
- 独立 ARM 对照同时发现旧 FMSUB 在精确抵消时会因“先减后取负”得到错误的 -0。
  现改为对 Rn 的符号位取反后执行 FMADD，保留单次舍入并匹配此次 ARM 正负零参考。

未实现或开放 DC ZVA，沿用用户接受的禁用策略。本轮没有扩展 syscall 兼容层。

## 验证

- 库与设备测试模块均以 `-j8` 构建成功。
- 新增 18 项参数化测试。旧实现 12 项失败；只收紧译码后 16/18 通过，剩余两项为
  S/D FMSUB 正负零差异；修正后新增测试及既有 boundary SIMD 专项 **94/94 通过**。
- 部署前后完整设备套件各 **3,584 项通过**：普通测试 3,583 项，跨 exec 测试在
  普通运行跳过后单独通过。跨 exec 的 guest/host 地址改变，子进程缓存命中且 queued=0。
- GNU 与 LLVM 对 **1,863 个编码**汇编一致，QEMU AArch64 提供 **7,452 次独立执行**参考。
  覆盖 S/D 的 FMADD/FMSUB/FNMADD/FNMSUB、所有 32 个加数寄存器、7 种重叠模式，
  加上全部 71 个原神编码。解释器及 JIT（寄存器映射开/关）结果匹配。
- 混合 region 在 FMA 前后重复读取其源和目的寄存器，核对缓存一致性及完整译码。
- 静态检查新规则不再拦截此次参考中的 FMA，原有 **2,960 个**合法饱和移位编码全部保留。
  既有独立 SIMD 正确性套件也在完整测试中通过。
- 候选共享库和实际安装共享库分别运行相同 ARM 程序，stdout 逐字节匹配 QEMU，
  `/proc/self/maps` 确认所加载路径；启用监控后均未生成缺失 JIT profile。
  探针私有环境 threshold=0、gear=1、cache=0；未把这些值改成应用全局设置。

测试输入为默认浮点控制下可精确表示的有限数。**不宣称完整 scalar FPCR/FPSR、
异常值、所有正负零组合或所有舍入模式已支持**；之前记录的其他 scalar FP 语义问题仍需单独审计。
本轮没有重新进入原神场景，实际游戏运行后的新增缺口仍需继续采集。

## 部署、备份与监控

备份路径：`/var/lib/waydroid/deploy-backups/20260926-083326-fma-decode/`。
旧库 SHA `5b0bc856a0f544a7cfbd181761b6bac08b7aa27383a2a79744c8a09a8eca9f58`；
旧库及 **78 份**回退记录归档已下载，并逐文件校验。原始记录、应用数据、持久缓存、
系统镜像和历史备份保留；没有清理操作。

开工时 Waydroid 已停止，先按设备流程启动测试环境。正式部署时停止用户 session/容器，
备份后原子替换库，重新启动 noctis 的图形 session 并恢复监控。首次短时启动等待到期时
boot property 尚未就绪；后续确认 `sys.boot_completed=1`，不是启动失败。

最终核对时间 `2026-09-26T08:36:15+08:00`：

- session/container RUNNING；容器宿主 PID 9347，zygote 207、system_server 472。
- 挂载库 SHA、build ID、框架进程映射匹配，没有旧的 deleted 映射。
- IR、code_cache、prewarm、fallback_monitor 全为 1；cache 128/16 MiB，
  mode `lite-translate-or-interpret`。监控非持久，之后重启仍须恢复。
- 本次宿主 boot ID `c5164938-ab04-40b3-8368-8cea70f86e84`，测试至部署未改变。
- Instagram 自启动重现已记录的 `setjmp checksum mismatch` / SIGILL（PID 3868、4550），
  框架进程稳定。没有将其算作本轮已解决问题，也不能声称 crash buffer 为空。

**新比较基线**：`logs/jit-fma-decode-20260926/deploy/snapshot-postchecks/`。
当前 build **27 个进程 / 15 个包**，dropped=0，缺口表实际解释计数 0；仅 DC ZVA
和三个 BRK 编码的拒绝。skipped=27,656,378 是另外未纳入缺口表的普通解释指令事件。
这份启动后快照不包含原神主进程，不能据此推断游戏所有场景已经零回退。
后续按新 build ID 和进程完整身份比较，不与旧库的 FMADD 累计值直接相减。

## 重现与回滚

源码未提交，既有工作区改动保留。`logs/jit-fma-decode-20260926/` 保存本轮补丁、
101 份冻结源码及 SHA 清单、构建/红绿测试记录、候选二进制、独立探针、部署与采样。
测试二进制 SHA `aad6ae04b5392aa31d5b5c2bda8e2061fa015314402c933c8d66bb825ac36131`。
独立参考生成器和原神编码输入保存在 [tests/fma-decode](../tests/fma-decode/README.md)。

回滚时先核对上述精确备份中的旧库 SHA，按 [设备流程](../../DEVICE.md) 停容器并恢复
overlay，再启动 noctis session、恢复 monitor。该旧库包含此次已修复的 FMA 译码回归，
回滚会重新引入它。本轮不是新的完整镜像发布。
