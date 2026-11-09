# SIMD 与系统边界 JIT 补齐及部署（2026-09-25）

后续发现本批饱和移位匹配过宽，导致原神 FMADD 回退；该译码与缓存分类回归已由
[2026-09-26 08:33 修复部署](BERBERIS_FMA_DECODE_20260926.md) 解决。以下为本批当时的记录。

**已于 21:44:23 CST 部署，21:47 完成安装后的核对。** 本轮只更新
`libberberis_arm64.so` overlay。新库 SHA-256 `5b0bc856a0f544a7cfbd181761b6bac08b7aa27383a2a79744c8a09a8eca9f58`，
build ID `16721ce2940696c03368cc66ee6599f9`。

## 覆盖范围

开工基线为 21:08 完整 Geekbench 后的记录；部署前再次只读采集到 31 个进程、17 个包，
没有新增编码、dropped=0。当前实际解释过的 **19 个编码**全部可翻译：

| 类别 | 实际缺失编码数 | 实现 |
| --- | ---: | --- |
| USQADD | 3 | LSX 饱和加/减与符号选择，独立累计 FPSR.QC |
| LD4R / LD2R | 4 | 扩展 LD1R–LD4R 所有宽度与三种寻址；全部读取成功后提交 |
| URSHL | 1 | LSX 舍入移位，处理 signed low byte 与恰好右移整个元素宽度 |
| SQSHL immediate | 2 | 扩展 signed/unsigned、scalar/vector、所有合法移位及 QC |
| ISB | 1 | 直接生成 LoongArch IBAR，保留 guest 标志 |
| MSR FPCR / FPSR | 3 | 写入 ThreadState；XZR、低 32 位与现有解释器契约一致 |
| MRS CNTVCT_EL0 | 1 | 直接运行时入口，沿用 19.2 MHz 单调时钟；同时覆盖 CNTPCT/CNTFRQ |
| IC IVAU / DC CVAU / DC CIVAC | 3 | IC 在退出 region 后失效对应 64 字节 guest 代码行；DC 使用数据屏障 |
| SVC | 1 | 直接调用现有 syscall 兼容层，保留 ABI 转换、信号、clone/exit 处理 |

SVC、counter 和 IC 使用静态运行时入口，先提交 PC、切换 residence，再调用 C++；
返回时重新分派并检查 pending signals，重新加载寄存器缓存。没有调用解释器解码器，
也没有将 guest syscall 直接变成宿主 syscall。Host-address relocation 支持持久缓存。
源代码保持 GPR/SIMD write-through、保留寄存器和静态 trampoline 约束。

另外修复解释器 USQADD/SUQADD、立即数 SQSHL/UQSHL 漏置 QC，并补 scalar USQADD 解码。
原本只有拒绝且实际解释为 0 的另四个 CNTVCT 编码也由同族实现覆盖。
BRK 是陷阱边界；DC ZVA 目前只被拒绝、没有实际解释，未计入这 19 个编码。

## 验证

- 库和设备测试模块 `-j8` 构建成功，宿主 LoongArch 汇编器 **38 项通过**。
- 本轮新增 **83 项**设备测试。部署前、部署后均 **3,566 项通过**：普通套件
  3,565 项通过，跨 exec 项在普通套件跳过后单独运行通过。
- GNU/LLVM 汇编一致；独立 QEMU ARM 参考 **3,535 编码 / 961,520 次执行**。
  解释器与 JIT（寄存器映射开/关）均匹配，覆盖饱和、全部低字节移位、重叠、inactive
  lanes、SP、非对齐、回绕寄存器列表及每个加载位置的异常恢复。
- 候选共享库与实际安装共享库分别运行同一 ARM SIMD 程序，输出逐字节匹配 QEMU。
- 两个库阶段的独立运行时探针均验证 syscall 成功/错误返回、SA_RESTART 阻塞读取、
  信号处理、fork/wait、共享 VM 线程创建/退出、counter/frequency，以及同地址 128 次
  自修改代码。探针的 `/proc/self/maps` 证明加载了相应私有/系统库。
- 四次探针运行均未生成缺失 JIT 回退 profile；实际安装阶段确认全局 monitor=1。
  探针强制 JIT threshold=0、gear=1、cache=0，正常应用属性未作此覆盖。
- 跨 exec：guest 和 host 地址均改变，子进程命中两个持久 region、queued=0；覆盖了新
  runtime helper 地址与原有 FP/rodata relocation。
- 普通全套用时约 37 秒（部署前）/86 秒（启动后）；这不是应用性能对比。

## 部署状态与新基线

备份 `/var/lib/waydroid/deploy-backups/20260925-214421-boundary-simd/` 包含旧库和 **71 份**旧回退记录；
旧库和归档已下载并逐项校验。旧库 SHA 为
`8b9ca9a3f03670b75ce52e91746f5fdc999a393622ab240700397bddeed7bf49`。
原始 profiles、应用数据、持久缓存、镜像和已有备份保留。

核对时间 `2026-09-25T21:47:26,565619410+08:00`：boot=1，session/container RUNNING，
容器 176126、zygote 208、system_server 459；系统挂载哈希、ELF ID 和进程映射一致。
IR/cache/prewarm/monitor=1，cache 128/16 MiB，mode=lite-translate-or-interpret。
monitor 非持久，Waydroid 再次重启后须恢复。检查时 crash buffer 为空。

**最新比较基线** `logs/jit-boundary-simd-20260925/deploy/snapshot-final/`：
**27 个进程 / 15 个包，dropped=0，记录的实际解释次数为 0**。
仅有 DC ZVA 与 BRK #0/#1/#0x5512 的拒绝记录；本轮 19 个实际缺失编码均未重现。
初始 snapshot/ 的 17 个进程基线已经被最终基线取代。
这不是重新跑完 Geekbench/原神的证明；用户继续运行后按新 build 和进程身份比较。

## 验证中发现的旧问题与测试修正

1. 持久缓存 prefix 测试原先用 SVC 代表不支持的指令；本轮换为不执行的 BRK 边界。
2. 跨 exec fixture 原先依靠恰好 64 条指令到达 stop PC。新增 runtime boundary 后 region
   被拆开，后续编译跨过该合成 stop，首次测试最终取指越过 fixture 页而 SIGSEGV。
   core 的 PC 证实到达 `0x4100001000`；fixture 已加显式 RET 至 stop，完整复验通过。
   `cross-exec-core-*.log` 保留证据；这是隔离测试进程，不是应用/框架崩溃。
3. 检查 MSR 时另确认旧 scalar FADD 路径没有完整遵循 FPCR、也没有正确合并 FPSR，
   并会改变 ambient FCSR。`focused-1.log` 保留证据。本轮直接 MSR 与已有解释器契约
   一致；FRINTX 专项验证了 FPCR-aware 运算、sticky FPSR 和 FCSR 隔离。
   **尚未完成旧 FADD/FSUB/FMUL/FDIV/scalar FMA 的浮点语义审计**，详见
   [测试说明](../tests/boundary-simd/README.md)。不得把这次补齐说成全部 FP 语义完成。

ART Java JIT/安兔兔 UX 热点、Instagram 已知 setjmp 问题仍独立于本轮。

## 产物与重现

本地 `logs/jit-boundary-simd-20260925/` 保存 before、this-task.patch、冻结源码 SHA、
final-candidate、构建/完整测试、两个 ARM oracle、部署/回滚证据与采样。
测试可执行 SHA `59b65bd429c3ce6113a6577cbc2e78eae180b0e721f1ea690b4e6630da136227`。
生成器与运行时探针在集成仓库 `tests/boundary-simd/`；源码未提交、未推送。
既有脏改动保留。本次是库部署，没有新 full-image release。

回滚使用上述精确备份的 `libberberis_arm64.so`；先核对旧 SHA，再按
[设备流程](../../DEVICE.md) 停容器、恢复 overlay、启动 noctis session 并恢复监控。
