# SSRA / SLI / dot-product / REV16 覆盖

日期：2026-09-25。**11:32:56 CST 已部署并验证。**
候选库 SHA-256 `7344d01db2274207f77bc5b3870cf49a19ece49a4e7ff850c577f3e777179278`，build ID `91761299673d782e25660e8279772305`。
设备已运行上述 SIMD 库，监控保持开启。旧库和旧记录已备份，原记录没有清理。部署验证见文末。

## 输入与新场景复查

[11:12 回退复查](BERBERIS_FALLBACK_REVIEW_AFTER_MATH_20260925.md) 的 4 类、6 个普通编码均已支持：

| 应用 | 指令 | 旧快照解释增量 |
| --- | --- | ---: |
| 原神 | SSRA 2S #24 | 34,730 |
| Google Play 服务 | SLI 4S #7/#12，3 编码 | 2,684 |
| Chrome | indexed SDOT 4S | 1,733 |
| Facebook | REV16 8B | 4 |

用户随后进入原神新场景，11:19 CST 导出与 11:12 对比：**没有新增机器码**。
原神新增 SVC 4,957,149 次、已知 SSRA 5,151 次，另有 BRK #1000 的 7 次拒绝而无解释增量。
37 个进程身份全部匹配前次快照，dropped=0，无计数器下降。
证据 `logs/fallback-review-20260925-scene-111939/`。在线导出与滚动留存仍有限制，
不能视为所有新场景都无缺口；这些运行记录来自已部署旧库，不是候选部署后的结果。

## 实现

新增直接 LoongArch/LSX lowering，不调用解释器来伪装 JIT 接受：

- SSRA/USRA：全部合法 B/H/S/D 向量宽度及 scalar D；完整移位宽度的 SSRA 加符号掩码，USRA 加零。
- SLI：全部合法宽度与 scalar D；保留目的 lane 的低位，处理 shift=0 及最大合法移位。
- SDOT/UDOT：2S/4S、whole-vector 与 indexed，覆盖全部四个 indexed lane。
  字节先符号/零扩展至 32 位再累加，避免四个 -128×-128 的结果在 16 位中间值溢出；按 32 位回绕，不设置 QC。
- REV16：8B/16B，每个 16 位字内交换字节。

共享解码器用于缓存分析与 lowering，拒绝保留的 Q=0/64-bit-element 和非法 scalar 宽度。
读取所有别名输入后才写目的；通过 StoreVectorResult/StoreV 写穿并刷新目的缓存。
Q=0/scalar D 清除高 64 位。临时向量只使用 vr0–vr3 和 vr9，保持 vr4–vr8 缓存保留。
USRA 的既有实现合入共享移位路径；NZCV、FPCR、FPSR/QC 保持不变。

SVC、IC/DC、ISB、BRK/GCS 仍按既有运行时/异常边界处理；本批不是 ARM ISA 全覆盖。

## 验证

- GNU binutils 与 LLVM 20 对 3,710 个编码一致（2,988 个不同机器码）。
- 独立 AArch64 QEMU 参考执行 29,680 次：34 个形态组、742 个立即数/lane 变体、5 种寄存器别名、8 个输入状态。
- 36 项专项设备测试通过。比较解释器与两种映射模式的 JIT，检查全部向量、GPR、SP 与标志；
  混合区域覆盖全部变体/别名，确保缓存输入与目的更新一致。6 个实际编码接受，非法 shift 形态拒绝。
- 完整设备测试 2,575 项通过；独立启用的跨 exec 用例通过，共 **2,576 个不同用例**。
  跨 exec 子进程改变 guest/host 地址后命中持久缓存，hits=1、queued=0、written=0。
- 冻结候选动态库通过私有 LD_LIBRARY_PATH 运行同一 ARM 参考程序，输出逐字节等于 QEMU。
  全部 2,988 个被测机器码均未出现在回退记录，dropped=0。
  探针仅记录设置状态的 MSR FPCR/FPSR 和退出/输出 SVC；不改变全局采集属性。
- `m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests berberis_runtime_arm64_loongarch64_microbench` 成功；
  两仓库 `git diff --check` 通过。未新增 assembler 指令、未改 ABI/系统镜像。

冻结产物：`logs/jit-simd-tail-20260925/final-candidate/`。

| 产物 | SHA-256 |
| --- | --- |
| `libberberis_arm64.so` | `7344d01db2274207f77bc5b3870cf49a19ece49a4e7ff850c577f3e777179278` |
| `tests` | `10c51ad3747c299b057c45de20cf5d86e9f35afc9488526b8d8c0ece9889df8c` |
| `microbench` | `7fbf2dd8ab62d424e8ee73694b5fb760acd798760f8fa74e9bfd73c2011f71cd` |

## 小基准

3 轮交替 JIT/解释，每轮 30,000 次、固定 CPU 0、仅测试进程关闭监控与持久缓存，
各轮结果 checksum 一致。下面为每 guest 指令耗时中位数，不能替代原神 FPS 或整机性能验证。
应用继续运行，可能影响调度与频率；没有据此声明全部旧路径无退化。

| 指令 | JIT ns | 解释 ns | 解释/JIT |
| --- | ---: | ---: | ---: |
| REV16 | 2.1168 | 79.9591 | 37.77× |
| SDOT | 8.4439 | 101.1767 | 11.98× |
| SLI | 1.1959 | 112.2864 | 93.89× |
| SSRA | 1.7903 | 67.3611 | 37.63× |

上一数学批次的 FMLA/FMAX 精确语义成本仍保留，本批没有修复该性能问题。

## 源码与后续

Berberis 有大量未提交工作，HEAD 不能重建此候选；本轮 5 文件增量、前后文件与哈希分别在
`logs/jit-simd-tail-20260925/{this-turn-source.patch,before-source,final-source,source-change-manifest.json}`。
测试位于 owning runtime 模块；可重现生成器与说明在集成仓库 `tests/simd-tail/`。
最终测试在 `final-validation/`，动态库验证在 `release-oracle/`，计时在 `microbench/`。
本库现已部署；后续使用文末的新基线与 build ID 分析。旧数学批次记录仅作历史参照。未提交、推送。

## 2026-09-25 11:32:56 CST 部署

按用户要求部署上述冻结 SIMD 库。旧数学库与 37 份回退记录备份在
`/var/lib/waydroid/deploy-backups/20260925-113255-simd-tail/`，归档下载至本地并逐文件核验哈希。
**本次没有清理原回退文件**；应用数据、持久代码缓存、镜像与历史备份保留。
停机后替换 overlay 库并恢复 noctis 图形会话；新旧记录必须按 build ID 分开分析。

部署后 2,575 项普通设备测试通过，独立跨 exec 用例通过，共 2,576 项。
已安装系统库通过 live monitor 属性运行 ARM 参考程序，输出与 QEMU 逐字节一致；
2,988 个不同被测普通编码没有回退，dropped=0。探针只记录 MSR FPCR/FPSR 与 SVC 边界。
Android `sys.boot_completed=1`，session/container RUNNING，库哈希/build ID 和 zygote/system_server 映射核对通过。
11:36:30 日志记录 Instagram PID 5251/TID 5393 的 `setjmp checksum mismatch`，与既有未解决症状相同，
尚不能确定本轮触发原因或与新指令的关系；未观察到框架重启。宿主 boot ID 本轮未变（`5ba34642-d7af-43a4-b858-99e1ad2e5862`）。
IR、代码缓存、预热、全应用 monitor 均为 1；模式 `lite-translate-or-interpret`，磁盘/内存缓存限额 128/16 MiB。
monitor 不是持久属性，Waydroid 重启后须恢复。

新基线 `logs/jit-simd-tail-20260925/deploy/initial-records-compressed/`：
导出 39 个新旧 profile，筛选 build `91761299673d782e25660e8279772305` 后为 10 个进程、7 个包，
dropped=0、skipped=5,784,167。当前新 build 仅 SVC（15,918 次解释）、DC ZVA（10 次拒绝）和 BRK #1（4 次拒绝），
后两者解释计数均为零；没有本轮原神进程。不要把保留的旧 build SSRA 等记录算成新库漏翻译。
这些是启动后后台基线，不是原神新库全路径或 FPS 验证。

部署证据在 `logs/jit-simd-tail-20260925/deploy/`：`deployment.json`、旧归档、
`correctness/`、`installed-oracle/`、`final-status.json`、初始采集与此报告。
未提交、推送；本次只是库 overlay 更新，不是完整镜像发布。

最终复查至 2026-09-25T11:38:10,553854610+08:00：zygote PID 206、system_server PID 457 保持不变；
Instagram PID 5251 于 11:37:37 出现启动超时 ANR，与前述 setjmp 异常一并保留证据。
未确认其原因，本次未修复既有 Instagram 启动问题。
