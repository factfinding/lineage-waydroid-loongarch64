# 原神数学与通用指令回退覆盖

日期：2026-09-24 完成覆盖；**2026-09-25 10:09:59 CST 已部署并清理旧记录。**
候选库 SHA-256：`5599f2fc4149c3aeedc00da8968d3215a6d6431db88d2954e4d7a9ee2a50dd83`。
ELF build ID：`052a02bf52ff24b2d3eee948243008ae`。
设备已使用上述数学/通用指令库；部署与新基线见文末。未提交、推送。

## 覆盖范围

输入为 [22:08 回退复查](BERBERIS_FALLBACK_REVIEW_AFTER_VP9_20260924.md)。
其中 84 个指令形态组、1,317 个普通机器码已全部通过映射开启/关闭两种模式的 JIT 接受检查。
1,262 个机器码有正的解释增量，共 1,065,695,431 次，占该留存快照解释尝试数的 **98.3037%**。
这是静态覆盖对应的历史计数，不是部署后的回退减少率，也不是 CPU 时间或游戏帧率。

主要补齐：

- FCMEQ/FCMGT/FCMGE、零比较 FCMLT/FCMLE、FABS/FNEG、FNMUL、FABD。
- FMLA/FMLS、indexed FMUL、FADDP、FMAX/FMIN 与 number/pairwise 形态。
- FRECPS/FRSQRTS、ARM 精确规格的 FRSQRTE 估算值、向量 FSQRT。
- FRINT N/P/M/Z/A/I/X，各舍入方向的 signed/unsigned FCVT，以及向量 SCVTF/UCVTF。
- SQSHL/UQSHL/SSHL、ABS、整数比较/位测试、min/max 与 pairwise/across reductions。
- ADDHN/SUBHN/RADDHN/RSUBHN 及 `2` 形式、UADALP、SSHLL/SHLL、indexed MLA/MLS/SQDMULH。
- 64 位 TBL 与跨 V31 回绕表、SMOV、ORR/BIC 立即数、标量 ADDP/SHL、高半部 FMOV。
- LDPSW、SIMD B/H 访存、LD3/LD4/ST3/ST4、LD1–LD4 lane load。
- CRC32/CRC32C、NZCV 读写、FPCR/FPSR/DCZID/CTR/MIDR 读取、DSB；放开合法的 STXP 相同数据源寄存器。

10 个剩余编码保持系统/异常边界：SVC（18,379,047 次）、IC（4,893）、DC（4,891），
以及零解释增量的 BRK、GCS 特性探测指令。没有把缓存维护或异常改成空操作。
本批不宣称覆盖全部 ARM ISA、FP16 或未来应用的新回退。

## 正确性与实现

新增运算直接发射 LoongArch/LSX 机器码，不调用解释器包装来获得“接受”。
维护现有 GPR/SIMD 缓存的写穿规则；`$vr4`–`$vr8` 保留给缓存，新增浮点临时值使用
调用者保存的 `$vr9`–`$vr16`。部分写入继续排除在目的寄存器缓存之外。

浮点处理包括四种舍入模式、FZ/DN、sNaN 优先级与 payload、正负零、IOC/DZC/OFC/UFC/IXC/IDC、
已有 FPSR 的累计，以及完整恢复宿主 FCSR。ARM 在舍入前判断 tininess；最小正规数边界会用
向零舍入重算进行判别，避免直接沿用宿主的舍入后判断。FZ 下溢不额外添加 IXC。
FRSQRTS 在融合运算前精确折半，避免中间溢出和重复舍入；零乘无穷大有独立处理。
FRSQRTE 使用整数构造的 ARM 估算表，通过显式 host-address relocation 引用。

普通 S 向量比较/minmax 使用 LSX 整数排序键；FMA 和倒数迭代有 LSX 快路径，
异常输入和边界处理移到区域尾部。只在舍入/异常使能不匹配或状态发生变化时写回宿主 FCSR。
解释器同步修正饱和移位 QC、标量 ABS/零比较解码，以及 min/max NaN/FZ 语义。
其它旧解释器浮点实现不是本批的全面修复对象，故预期值直接来自独立 ARM 执行。

结构加载先完成读取，再提交寄存器与基址；每个故障点保留恢复出口。
结构存储允许已经完成的内存写入保留，不声称跨页存储具有事务回滚性质。

## 验证

最终候选（工作区 `logs/jit-math-coverage-20260924/final-candidate/`）：

| 产物 | SHA-256 |
| --- | --- |
| `libberberis_arm64.so` | `5599f2fc4149c3aeedc00da8968d3215a6d6431db88d2954e4d7a9ee2a50dd83` |
| `tests` | `48c5ce98eafaa18436f99ca43aeb570f606bee29a2e3dcfcfa62f44bce47c21d` |
| `microbench` | `228a9c792a27f54a57f24168d2f803b2ea673edde4c21983a12dc1bdc1acf9a2` |

- 设备：2,539 项普通用例通过，加单独跨 exec 用例，共 **2,540 项**。
- 跨 exec：guest 与 host 地址均变化，子进程 `hits=1, queued=0, written=0`。
  同时执行 FRSQRTE 表引用、FMLA 快路径、FMAX NaN 慢路径，验证持久缓存重定位。
- 宿主：35 项 LoongArch assembler、30 项 ARM decoder/相关解释器、95 项 min/max 用例通过，共 **160 项**。
- 独立参考：GNU/LLVM 对 3,207 个整数编码及 909 个 FP/GPR 编码一致；
  QEMU AArch64 共 **1,888,056 次**执行，包括全部 384 个估算桶的 S/D 核对。
- 差分含别名、inactive lane 清零、舍入/FZ/DN、FPSR、宿主 FCSR、强制 SIMD 缓存读写、
  memory/writeback；额外测试结构访问每个故障点、标记/未对齐小宽度访存及 signed pair。
- `git diff --check` 通过。构建上限 `-j8`；库、runtime tests、microbench 与两组 host tests 构建完成。

复现源码见 [tests/math-coverage](../tests/math-coverage/README.md)。
最终日志为 `final-validation-v3/`、`host-final.log`、`arm64-host-final.log`、`arm64-minmax-final.log`。
早期迭代失败日志仍保留；它们不是最终候选的验证结论。

## 性能与限制

`microbench-validated/` 与冻结的 microbench 哈希一致。固定 CPU 0，3 轮中位数，
IR 开启、回退监控与持久缓存关闭；应用保持运行，时序存在负载噪声。
以下为 ns/guest instruction；解释器耗时仅作为当前实现对照，不代表两者历史浮点语义完全相同。

| 新专项 | JIT | 解释器 | 比值 |
| --- | ---: | ---: | ---: |
| 浮点比较 | 4.4291 | 72.4088 | 16.35× |
| 倒数迭代 FRECPS/FRSQRTS | 14.8729 | 95.0867 | 6.39× |
| FRSQRTE | 61.2044 | 86.5972 | 1.41× |
| FMA | 14.3122 | 65.3781 | 4.57× |
| FNMUL | 18.4098 | 21.0713 | 1.14× |
| 转换/舍入 | 15.7824 | 44.8094 | 2.84× |
| 饱和移位 | 10.0419 | 169.7343 | 16.90× |
| 窄化 | 0.9681 | 142.3342 | 147.02× |
| signed pair / byte load | 0.8706 | 27.9624 | 32.12× |
| 结构访存 | 5.6364 | 170.5075 | 30.25× |

**原有热路径存在性能代价，不能给出整机无退化结论。** 对比已部署 VP9 版的独立基准：
`mixed`（含已有 4S FMLA）从 0.5276 变为 8.1932 ns/guest，生成体积 1,068→52,716 字节；
`simd_fmax4s` 从 0.8899 变为 3.5864 ns/guest，体积 2,080→114,208 字节。
新增精确语义及快/慢路径扩大代码体积，浮点状态处理也有成本；其它极短控制核同样有测量噪声。
本次没有重新测试原神视频 FPS、整机流畅度或应用启动稳定性；部署后的净收益需要重新采集。
后续优化应优先压缩/复用浮点慢路径并降低 FMA 状态维护成本，不能退回错误的 NaN/FPSR 处理。

## 本地证据与下一步

Berberis HEAD `3647dbf15a7350f8a289d9bc262534c4870482af`，集成仓库 HEAD
`0b2b2afba59387ad70aae11cbba4e509145be164`；已有大量未提交改动，HEAD 不能单独复现候选。
本批 15 个 Berberis 文件的增量保留在 `this-turn-source.patch`、`before-source/`、
`final-source/` 与 `source-change-manifest.json`。构建和采集产物仍放在工作区 logs 中。

设备 monitor 保持开启；新采集必须按本次 build 与下述基线对比。旧 VP9 记录已归档。

## 2026-09-25 部署与新采集基线

10:09:59 CST 已部署冻结数学/通用指令库，SHA-256 `5599f2fc4149c3aeedc00da8968d3215a6d6431db88d2954e4d7a9ee2a50dd83`，build ID `052a02bf52ff24b2d3eee948243008ae`。
部署前 Waydroid 已停止；38 份旧回退记录停机归档，并在本地逐文件校验后清理。
旧库（`79d7db313e49eef234fb32f62579dd2ef59b2bb1b247b6a1b8659ca9159b6d95`）及原始记录备份：`/var/lib/waydroid/deploy-backups/20260925-101000-math-coverage/`。
只替换 overlay 库，应用数据、持久代码缓存、镜像和历史备份保留。

部署后完整测试 2,539 项通过，另行启用跨 exec 用例通过，共 2,540 个不同用例。
已安装系统库/live-property 探针运行 10,000 次 FRINTX，没有 FRINTX 回退；
记录 10,001 次 SVC（包括退出），v2 profile、零丢弃。
Android `sys.boot_completed=1`，session/container RUNNING，挂载库哈希及 zygote/system_server 映射核对通过。
crash buffer 为空；部署前后宿主 boot ID 均为 `5ba34642-d7af-43a4-b858-99e1ad2e5862`。
IR、持久缓存、预热、全应用监控均为 1；模式 `lite-translate-or-interpret`，缓存限额 128/16 MiB。
监控开关不是持久属性，Waydroid 重启后须恢复。

新初始基线：`logs/jit-math-coverage-20260924/deploy/initial-records-compressed/`。
10 个进程、6 个包，全部来自本次 build；dropped=0，skipped=4,536,856（主动跳过，不是丢弃）。
只观察到 SVC（10,721 次解释）和 DC ZVA（10 次 JIT 拒绝、0 次解释）。
没有本轮原神进程记录，不能将后台基线或旧快照覆盖率当成原神零回退结论。
上次原神所在快照的普通指令缺口已覆盖；系统/异常边界仍保留，新场景是否还有普通缺口待新采集。

部署证据：`logs/jit-math-coverage-20260924/deploy/`，包括备份清单、旧记录归档、
测试、系统库探针、状态及新基线。没有原神视频 FPS 或整机净性能结论；既有 FMLA/FMAX 成本仍见上文。
