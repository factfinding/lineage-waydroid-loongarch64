# 安兔兔长跳转修复与新指令覆盖（2026-09-25）

已于 **2026-09-25 13:55:16 CST 部署并验证**，详见[部署报告](BERBERIS_ANTUTU_DEPLOY_20260925.md)。
下文为源码修复与候选验证结果；部署后测试及新采集基线见部署报告。

## 修复范围

- 解决安兔兔第二次退出日志中的宿主条件跳转偏移越界：16 位位移的实际
  131,088 字节超出 131,068 上界。未绑定的条件标签预留一条指令，远目标
  原位改为反条件跳过 + B26；已绑定的近目标保持单条分支。覆盖 BEQ/BNE、
  BLTU/BGEU、BEQZ/BNEZ 的 16/21 位形式，不占用额外寄存器，不移动标签、
  访存恢复点或缓存重定位。近的前向分支保留 NOP 槽；裸立即数 API 仍校验范围。
- 本轮实采 **79 个普通编码全部可 JIT**：SQSHRN/SQRSHRN、SQXTN/UQXTN
  及高半部、unsigned indexed UMULL、FRECPE 2S、TBX、FP16 FCVTL/FCVTN、FMAXV。
  同时覆盖相邻合法向量宽度、移位量、indexed lane、表寄存器数量和别名。
- FRECPE S/D 标量/向量使用 ARM 规定的整数估算算法，替换旧 4S 全精度除法。
  FP16 转换处理舍入、FZ、DN、AHP，并按转换规则忽略 FZ16；精确的正规半精度
  数值走整数 SIMD 快速路径。特殊值路径保留完整语义，宿主 FCSR 不变。
- 修复解释器上述 vector 饱和缩窄和 shift-narrow 路径遗漏 FPSR.QC 的问题。
  FP 解释器仍不能作为 FRECPE/半精度全部语义的参考，验证采用独立 ARM 执行。
- 保留 GPR/SIMD 缓存写穿、寄存器保留、信号恢复和持久代码缓存规则。

## 验证结果

- `m -j8 berberis_host_tests libberberis_arm64 berberis_runtime_arm64_loongarch64_tests berberis_runtime_arm64_loongarch64_microbench` 构建通过。
- 宿主汇编器 36 项通过，覆盖正反向精确边界、131,088 字节和远分支恢复映射。
- 设备完整套件 **2650 项通过，加单独跨 exec 1 项，共 2651 项**。
  跨 exec 在 guest/host 地址改变后命中磁盘代码缓存，子进程不重新排队编译。
- 所有六种远条件分支在真/假、正/反向路径执行通过；192 条 FMAX 组成的
  超 128 KiB 翻译区域在普通、NaN、FZ 路径通过，开启/关闭寄存器映射均一致。
- GNU/LLVM 2,739 个编码检查一致（2,279 个不同编码）。独立 QEMU 执行
  整数 21,600 次、浮点 319,488 次、半精度全位型 262,144 次，共 **603,232 次**。
  浮点覆盖 64 个 FPCR 组合；另穷举 65,536 个 half 位型的 16 个转换控制组合。
- 冻结候选动态库通过三个 ARM 程序，输出逐字节等于独立 QEMU。
  所有被测普通编码均无回退记录，dropped=0；只记录设置状态的 MSR FPCR/FPSR 与 SVC。
- 首轮完整回归发现新 narrowing 分派误拦截 immh=0 的 ORR/BIC 立即数编码；
  已补 immh 守卫并通过最终完整回归。中间失败证据保留在日志，不计为通过结果。

## 性能与限制

设备 CPU 0，缓存/监控仅在测试进程中关闭，三轮交替测试取中位数。
旧 SIMD-tail 小基准作控制，所有控制 checksum 一致。小基准不是应用 FPS 或跑分成绩。

| 新内核 | JIT ns/guest | 解释 ns/guest | 比值 |
| --- | ---: | ---: | ---: |
| fcvtl | 13.7900 | 47.4693 | 3.44× |
| fcvtn | 2.7647 | 50.6096 | 18.31× |
| fmaxv | 58.2498 | 70.7211 | 1.21× |
| frecpe | 25.4104 | 42.8555 | 1.69× |
| sqshrn | 3.0839 | 81.6965 | 26.49× |
| sqxtn | 3.0933 | 83.6005 | 27.03× |
| tbx | 27.8897 | 40.5057 | 1.45× |
| umull | 0.8329 | 90.3534 | 108.48× |

FCVTN 此项输入可精确表示为 half，命中快速路径；18.31× 不代表舍入或特殊值路径的收益。
旧内核控制最大增幅 9.05%（conditional_fallthrough，0.2188→0.2386 ns/guest）；
FMAX 4S 控制约增加 5.91%。前向条件分支的预留槽有代码体积和执行成本。
精确 FP 特殊值处理的性能成本仍存在，以上 FP 解释器速度仅供成本参照，不代表语义等价。
本轮没有重新完成安兔兔 UI/全套跑分；只能确认日志中的越界机制已修复并有回归覆盖，
不能据此保证应用没有其他退出原因。第一次停止缺少断言正文，仍不能证明与第二次同因。
SVC、MSR、IC/DC、ISB、BRK 等系统边界仍保留。原神没有本轮新运行证据。
Instagram 的 setjmp 问题、旧数学 FMLA/FMAX 性能成本仍是独立未解决事项。

## 候选与证据

- 库 SHA-256 `b54600f6da72eb100413d6aced7d56eff47c17af1322adab1a1ae2356fae3bcd`，build ID `10f5ced967cfe2984b2cc207b1149029`，2,040,184 字节。
- tests SHA-256 `c41dea14bb9ef85ef5bdbf509db5d3bb0c8b77492f39c2201c8d3ef2db903eaf`。
- microbench SHA-256 `790756299ace0fc7717307b45d7e90748771970a314b6369f157ce5ef6b4313f`。
- 工作区证据 `logs/jit-antutu-coverage-20260925/`：`final-candidate/`、
  `final-validation/`、`host-assembler-final.log`、`release-integer/fp/half/`、
  `microbench/`、三个 `*-oracle/`、前后源码、增量 patch、SHA 清单。
- 可重现生成器位于集成仓库 `tests/antutu-coverage/`；Berberis 新测试位于
  `runtime/arm64/antutu_coverage_loongarch64_test.cc`。
- 工作区既有未提交工作均保留，本轮没有 commit/push。候选不是完整镜像发布。

已按 DEVICE.md 的库 overlay 流程部署，备份旧库、恢复监控并保存新 build 基线。
