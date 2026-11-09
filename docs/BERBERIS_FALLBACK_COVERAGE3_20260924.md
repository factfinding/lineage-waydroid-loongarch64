# 第三批应用回退覆盖：已验证并部署

日期：2026-09-24。输入为 18:16 的应用回退增量分析：`logs/fallback-review-20260924-1816/REPORT.md`。本轮完成修改、构建与验证，随后按用户要求于 19:17 CST 部署、重启 Waydroid，并归档清理旧回退文件以开始新采集。应用数据保留；未提交或推送。

## 覆盖范围

| 组 | 本轮覆盖 |
| --- | --- |
| SIMD 搬移/复制 | scalar MOV/DUP B/H/S/D 所有源 lane；vector DUP 的合法元素/Q 形态和 GPR 来源 |
| 重排 | ZIP1/2、UZP1/2、TRN1/2 全部合法 B/H/S/D 元素及 Q 形态 |
| 无符号扩宽 | USHLL/USHLL2 B→H、H→S、S→D 的全部位移；UADDW/USUBW、UMLAL/UMULL 及其 `2` 形态 |
| 整数向量 | MLA/MLS B/H/S、vector ADDP/NEG 合法元素/Q 形态；USHL 向量及 scalar D |
| 多项式乘法 | PMULL/PMULL2 的字节及 64-bit polynomial 形态；无输入相关分支或查表地址 |
| 结构存储 | ST2 合法元素/Q、无回写/立即数/寄存器 post-index，支持向量寄存器列表回绕 |
| 原子位操作 | LDCLR/LDEOR/LDSET 的 B/H/W/X、A/R/AR 及 zero-register 别名 |
| 定点转换 | scalar FCVTZS/FCVTZU S/D→W/X，全部合法 fractional-bit 立即数 |
| 浮点一元 | scalar FSQRT S/D、scalar FCVT S↔D、S/D FCVTN/FCVTN2/FCVTL/FCVTL2 |

这是这批具体形态的覆盖，不是全部 ARM64 指令或全部回退清零。SVC/syscall、其余估算/饱和/浮点运算和 broader runtime 问题不据此宣称解决。

## 语义与实现约束

- 新 SIMD 结果先完整归一化，再经 `StoreV` 写穿 `ThreadState`；源/目的重叠先保存源。保持 `$s0`–`$s6`、`$vr4`–`$vr8` 的映射规则及 `$tp`、r21、ART `$s8` 保留规则。
- ST2 在所有访存完成后才回写基址。已验证首个或第二个存储发生 page fault 时，guest PC、向量和基址保持可恢复；结构存储本身不承诺跨页事务原子性。
- W/X 原子位操作使用 LA full-barrier 原子指令，B/H 使用包含字的 LL/SC，release 屏障在成功存储前。未对齐地址先退出到既有 runtime fallback，避免静默执行错误的包含字操作；没有宣称修复整个运行时的对齐信号语义。
- 定点转换以 exponent/mantissa 整数运算实现饱和、IOC/IXC/IDC 和 FZ；同时修复解释路径，包含 WZR/XZR 丢弃目的寄存器。没有调用解释器或 dispatcher 来完成新指令。
- 一元 FP 使用原生转换/平方根，NaN payload、DN、输入 FZ 和窄化的输出 FZ 显式按 ARM 处理。独立 oracle 捕获到 ARM 在舍入前判定 tininess 的差异，已补齐“微小 D 舍入到最小正规 S”的 UFC。
- S→D 在 NaN/FZ 分类后精确，不需要 FCSR 切换。其余 FP 仅在 host rounding 与 guest 不同时切换并恢复；每次原生 FP 运算后立即读取 Cause[28:24]，映射到 guest FPSR，避免导入已有 host 累积异常。不能将这个“单条运算后立即读取”策略推广为普通 `fetestexcept` 的累积标志实现。
- 完整回归发现 USHLL 的宽匹配与 `MVNI .4H/.8H, LSL #8` 重叠；已排除 immh=0 并让其落入原有 modified-immediate 路径。旧用例随后全部通过。

## 验证

- 最终候选 **1,729 项普通设备测试通过**；默认跳过的 fresh-exec 持久缓存用例单独通过，共 **1,730 项不同测试**。子进程 guest/host 地址均变化，命中持久化代码且未重新排队编译。
- 新增 527 项测试，包括混合区域、源/目的重叠、原子并发线性化、访存恢复、非对齐原子退出、内部生成分支重定位、FP host 环境隔离。
- **32 项 LoongArch 汇编器测试、21 项 decoder 相关测试通过**；其中 3 项 DecoderObjdumpDiff 测试含 48,032 编码的无误派发检查，另有 18 项 ARM64 decoder 用例。
- GNU/LLVM 编码一致性和 AArch64 QEMU 参考执行：整数/存储 3,900 次、定点转换 7,483,392 次、一元 FP 834,816 次，合计 **8,322,108 次**。另独立核对 240 个原子编码。QEMU 是独立软件参考，不是 ARM 真机验证。
- `libberberis_arm64`、runtime tests、microbench、host tests 构建通过；`m -j8 nothing` 产品配置通过。构建未超过 `-j8`，没有重建完整镜像。

## 性能与限制

与已部署第二批库的八类 compiler-generated ARM64 负载进行五轮交替对照；checksum 全部正确。监控/代码缓存只在独立基准进程中关闭，IR 开启，绑定 CPU 0。

| 负载 | 稳态耗时变化 |
| --- | ---: |
| decimal_parse | +0.91% |
| hash_bytes | +0.13% |
| rle_expand | -1.16% |
| pointer_chase | -0.02% |
| vector_mix | +0.20% |
| float_dot | +0.14% |
| indirect_calls | -0.25% |
| atomic_update | +0.27% |

五个既有控制微基准使用同进程双 translator 后端做七轮交替对照，生成代码逐字节一致；延迟变化 −1.75% 至 +0.61%，通过 3% 门限。

以下是最终候选的专项微基准，三轮中位数；解释对照为同一候选的解释实现（包含本次语义修复），不能当作上一部署库的 App 加速比。

| 专项 | JIT ns/指令 | 解释 ns/指令 | 比值 |
| --- | ---: | ---: | ---: |
| general_bitwise_atomic | 10.9911 | 35.8465 | 3.26× |
| general_fp_fixed_to_int | 4.5288 | 28.3003 | 6.25× |
| general_fp_narrow | 14.9873 | 91.3722 | 6.10× |
| general_fp_sqrt | 11.9360 | 67.7426 | 5.68× |
| general_fp_widen | 4.6454 | 89.1392 | 19.19× |
| general_lane_copy | 0.4747 | 39.7451 | 83.73× |
| general_pair_add | 0.5684 | 203.1989 | 357.49× |
| general_pmull | 90.8474 | 151.6846 | 1.67× |
| general_st2 | 0.5525 | 78.2816 | 141.69× |
| general_unsigned_wide | 0.5893 | 133.3649 | 226.31× |
| general_ushl | 41.0022 | 207.3866 | 5.06× |
| general_zip_bytes | 0.3909 | 82.7699 | 211.74× |

FCSR 优化前平方根为 41.8333 ns/指令、窄化为 36.4209；最终降至 11.9360 和 14.9873，并重新通过全部正确性测试。

**既有 scalar FCVT D←S 有明确退化**：为补齐 NaN/FZ/FPSR，七轮专门对照从 0.6687 增至 2.7587 ns/指令，约 +2.09 ns（+312.55%）；64 条重复指令生成区从 1,056 增至 11,808 字节，编译耗时 +356.62%。这一专项超出 3% 门限，不能把本轮写成“所有微基准无退化”。后续可压缩分类/冷路径，但不能删掉已验证的语义来掩盖开销。

没有新的实际游戏帧率或 App 启动时间结论；回退频次也不能转换成这些结论。

## 候选、源码与证据

候选库 SHA-256：`8b549bbd0f386ab928b0a53c57ee99d9d59be8fba05142bc7607684de423e562`。
候选 ELF build ID：`f1527cf72e99fcc90462b6914b26aee7`。

本地产物根目录：`logs/jit-fallback-coverage3-20260924/`。

| 路径 | 内容 |
| --- | --- |
| `final-candidate/` | 已核对测试/性能记录哈希的库、tests、microbench 及 `hashes.json` |
| `before/`、`this-turn-source.patch`、`source-change-manifest.json` | 修改前脏树快照、本轮增量和最终源码哈希；不是整棵 dirty tree 的提交 |
| `device-release/` | 最终全套正确性、跨 exec 与测试二进制 SHA-256 |
| `oracle-integer/`、`oracle-fixed/`、`oracle-unary/`、`oracle-atomic/` | 独立编码/执行依据 |
| `assembler-tests.log`、`decoder-tests.log`、`product-config.log` | host 与产品配置检查 |
| `workloads-release/`、`microbench-release/` | 最终泛化负载及新指令专项，均记录候选哈希 |
| `paired-controls/`、`paired-existing-fp/`、`ab-control/` | 双后端控制及既有 S→D 退化证据 |
| `device-final-status.txt` | 确认仍运行第二批库、boot completed、监控开启 |

早期 `device-full/` 记录的是修复 MVNI 匹配前的失败；`microbench-final/` 为 FCSR 优化前结果。最终结论以 `device-release/` 和 `*-release/` 为准。

可维护的独立生成器和说明见 [tests/fallback-coverage3](../tests/fallback-coverage3/README.md)。修改集中在 Berberis 的 region translator、assembler、interpreter、runtime tests 和 microbench。源码尚未提交，Git HEAD 不能单独重现候选。

## 19:17 CST 部署与新采集起点

按用户要求部署第三批库并重启 Waydroid。先停容器，再从宿主实际数据目录
`/home/noctis/.local/share/waydroid/data` 归档 99 份旧 v1/v2 回退文件，逐文件 SHA-256
核对本地副本后才删除原文件。停机后 `/data/user/0` 的绑定已卸载，实际文件位于宿主
`data/data/<package>/code_cache/berberis-fallback/`；首次扫描空目录后已据此修正。
只清理这些记录，没有清理应用数据、代码缓存、完整镜像或部署备份。

- 已安装 SHA-256：`8b549bbd0f386ab928b0a53c57ee99d9d59be8fba05142bc7607684de423e562`；build ID：`f1527cf72e99fcc90462b6914b26aee7`。
- 旧库及记录备份：`/var/lib/waydroid/deploy-backups/20260924-191638-fallback-coverage3/`，旧库 SHA-256 `4ce4b5c36a4cffe79dddfeb157cc106d2130e634a8bde16b1c6c59f260dadc3c`。
- 本地旧记录：`logs/jit-fallback-coverage3-20260924/deploy/old-fallback-profiles.tar.gz`；
  `cleanup-manifest.json` 逐文件记录路径、大小和 SHA-256。
- Android 已启动，session/container 均 RUNNING，实际系统库哈希、build ID 和
  zygote/system_server 映射通过核对。IR、持久缓存、预热和全应用回退监控开启。
- 已安装系统库的实时属性测试记录 10,000 次 FRINTX 回退，v2 build ID 正确、零丢弃。
- 新初始基线：`logs/jit-fallback-coverage3-20260924/deploy/initial-records-compressed/`，
  4 个进程、3 个包，全部属于新版，`dropped=0`；`skipped=1,107,324` 是主动跳过事件。
  此基线在 19:18 CST 导出，仅包含启动后后台应用，不包括用户接下来的新使用记录。

后续分析仅筛选新版 build ID，累积快照按进程身份取最大值去重后减去这份基线。
监控属性不持久，Waydroid 再次重启后需恢复 `berberis.fallback_monitor=1`。
部署证据位于本轮 `deploy/`；部署前的 `device-final-status.txt` 只代表旧时间点。


部署后相同测试二进制复测通过 1,729 项普通用例及单独跨 exec 用例，共 1,730 项；最终检查 crash buffer 为空。
