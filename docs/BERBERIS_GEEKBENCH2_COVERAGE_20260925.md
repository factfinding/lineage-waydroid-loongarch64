# Geekbench 第二批覆盖与部署（2026-09-25）

2026-09-25 18:55:52 CST 已替换设备库；部署后的验证见下方。
来源 `logs/fallback-geekbench-after-deploy-20260925-183747/ordinary-gaps.json`，
本轮补齐 **14 类/61 个普通缺失编码**及同族合法形式：
SABD、SADALP、SHADD、SHSUB、UHSUB、SRHADD、UABAL/2、SQABS、SQNEG、
scalar SQXTN、FACGT、fixed SIMD SCVTF、fixed vector FCVTZS、SIMD STNP。
额外覆盖 FACGE、UCVTF、FCVTZU、LDNP。
SVC、FPCR/FPSR 系统寄存器等解释边界不计入本轮普通缺口。

## 实现与验证

整数运算直接生成 LSX；减半加减在相加前移位并补低位进位，保留符号和溢出语义。
SADALP/UABAL 先读取原累加器再统一写回。饱和运算按活动 lane 累加 FPSR.QC，
scalar SQXTN 清零其他 lane。目的寄存器继续写穿 ThreadState，缓存分析与翻译共用判定。
FACGT/FACGE 复用比较路径并去除符号，保留 NaN/FZ/异常标志处理；
SCVTF/UCVTF 使用精确的二次幂缩放，FCVTZS/FCVTZU 复用精确尾数转换。
STNP/LDNP 复用成对访存、TBI 和逐访问恢复点，不回写地址寄存器。

独立参考测试发现旧解释器的 scalar/vector SQABS/SQNEG 与 scalar SQXTN
遗漏 FPSR.QC，本轮一并修复。没有改动其他饱和指令的解释路径。

构建：`m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests`，随后
使用同一 Soong 图增量重建。没有构建或替换全量镜像，没有测跑分提升。

新增 790 项设备测试：整数/访存 73 组、浮点 714 组、现场编码/混合缓存/保护页 3 项。
GNU 2.42 与 LLVM 20.1.2 编码一致，QEMU 8.2.2 独立 ARM 参考：

- 整数/访存 485 个编码、31,040 次执行；包括 B/H/S/D、scalar/vector、
  累加器/源重叠、符号极值、非活动 lane、SP/非对齐地址、成对偏移上下限。
- 浮点 2,142 个编码、4,386,816 次执行；全部合法定点小数位数，16 种 FPCR，
  NaN/Inf/subnormal、整数极值和舍入边界，检查 FPSR 与宿主 FCSR 保持。
- 保护页测试逐一触发 STNP/LDNP 每个宿主访存的错误，验证原 guest PC、
  地址寄存器和完整向量状态；混合 region 检查寄存器缓存写回。

生成器与复现说明：[tests/geekbench2-coverage](../tests/geekbench2-coverage/README.md)。
部署前完整设备回归 3,482 项通过；另外跨 exec 1 项通过，共 **3,483 项**。
候选库执行两组真实 ARM 探针，4,417,856 次结果全部匹配 QEMU；
被测普通编码无解释/拒绝，dropped=0。探针中的 MSR FPCR/FPSR 和 SVC 仍经过解释边界。

## 部署与回滚

新库 SHA-256 `8b9ca9a3f03670b75ce52e91746f5fdc999a393622ab240700397bddeed7bf49`，
build ID `a6594ae3cb21c9d8f3dfdbe07882fa4b`。
仅更新 `/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so`。
旧库 SHA `a81234d19e3049a40dcc58d28a720f1b658dbccf926783abcfc5bb16f0649c9a`，
备份 `/var/lib/waydroid/deploy-backups/20260925-185550-geekbench2-coverage/`。
旧库和 66 份旧回退记录均下载并逐文件验证；原记录、应用数据、持久缓存与镜像保留。
15:25 ART/runtime APEX 与回溯修复不变。

首次安装在停 session 后被旧库哈希断言拦下：准备脚本替换短文件名时错误替换了
旧 SHA 前缀。此时尚未写库；修正断言并核对真实旧 SHA 后继续完成备份与原子替换。
原失败日志保存在 `deploy/install-first-attempt.log`，未绕过哈希校验。

源码保持未提交。证据目录 `logs/jit-geekbench2-coverage-20260925/` 保存
本轮前态、差分、所有未提交源文件快照与 SHA、最终候选库/测试 SHA、构建日志、
参考执行程序、完整回归、候选/安装库探针以及部署和监控快照。
回滚按 DEVICE.md 停 session/container，核对上述备份 SHA 后替换库，
以 noctis 重启 session 并恢复 Berberis 属性；不清理应用数据。

## 部署后确认

完整回归再次通过 3,482 项，跨 exec 单独 1 项通过，共 **3,483 项**。
安装库的两组 ARM 探针均再次匹配 QEMU；未设置 LD_LIBRARY_PATH，也没有用环境变量
强制 monitor，已检查系统库 SHA 与 monitor 属性。2,627 个被测普通编码无回退、
dropped=0。系统边界 MSR FPCR/FPSR 与 SVC 仍有预期解释次数。

最终状态检查：2026-09-25T18:59:31,214379650+08:00。
boot completed=1、session/container RUNNING，zygote 206/system_server 470 的库映射
与初次启动检查一致且无 deleted 标记；宿主 boot ID 保持不变。
IR/cache/prewarm/monitor 均为 1，磁盘/内存缓存 128/16 MiB。
属性恢复脚本的初始 24 秒启动等待窗口未完成；随后只读检查确认 boot=1，未重复重启。

crash buffer 在 18:58:08 重现 Instagram PID 3518 的已知
`setjmp checksum mismatch`，18:58:37 有 SIGILL tombstone；框架没有重启。
该签名在本轮前已有记录，本轮未宣称修复。证据 `deploy/post-crash.log`。
初次启动检查时 crash buffer 为空，最后检查已非空，不能以初次检查替代最终状态。

启动基线 `deploy/snapshot/` 为 13 个新 build 进程/8 包，dropped=0，
仅 SVC 实际解释、DC ZVA/BRK 拒绝，无普通缺口；最终采样另存 `deploy/snapshot-final/`。
没有重新运行完整 Geekbench/原神场景；完整应用或新场景仍需要继续运行后采样。
本轮没有宣称所有应用零回退、跑分提高或 ART UX 卡顿已修复。

### 最终采样的新一批缺口（尚未补齐）

`deploy/snapshot-final/` 最终保留新 build 30 个进程/16 个包，dropped=0。
应用在部署后启动触发另 **5 类/10 个普通编码**：USQADD、LD4R、LD2R、URSHL、
立即数 SQSHL，共 235327 次累计解释。本轮原 61 编码均未重现。
清单 `deploy/snapshot-final/ordinary-gaps.json`，应用/计数汇总 `REPORT.md`。
这是下一轮待补齐清单；“被测普通编码无回退”只指本轮探针覆盖，不能写成最终全应用无回退。
