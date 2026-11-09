# VP9 软件解码解释回退覆盖

日期：2026-09-24。**已于 21:04 CST 部署**并重启 Waydroid。
部署库 SHA-256 `79d7db313e49eef234fb32f62579dd2ef59b2bb1b247b6a1b8659ca9159b6d95`，build ID `00b84817dbb05375fca9ea2c1033ab76`。
停机后归档并逐文件校验 30 份旧回退记录，随后清除这些旧文件；应用数据、持久代码缓存、
镜像与历史备份保留。旧库和记录备份于 `/var/lib/waydroid/deploy-backups/20260924-210400-vp9-coverage/`。
Android 启动完成，IR/cache/prewarm/回退监控均为 1；宿主未重启，crash buffer 为空。
部署后 1,949 项普通测试与单独跨 exec 用例再次通过，安装库探针记录 10,000 次 FRINTX，零丢弃。
新基线在 `logs/jit-vp9-coverage-20260924/deploy/initial-records-compressed/`：
24 个进程、14 个包，全部为新 build，dropped=0。未提交/推送。

## 采集与范围

前置诊断见工作区 `logs/genshin-video-20260924/REPORT.md`。视频使用 ARM64
`libcri_mana_vpx.so` 中的 VP9 软件解码，不走 Android MediaCodec。
15 秒间隔的两个回退快照保留于 `logs/jit-vp9-coverage-20260924/{before,after}/`。

本次进程增量共 63,644,741 次解释事件，1,785 个机器码；按 example/rejection PC 落入
VP9 库范围筛选，得到 32 类、1,417 个机器码，对应 54,526,490 次事件。
计数按整进程机器码聚合，示例 PC 不代表所有次数均来自该库，不能把它当作独占
线程归因或 CPU 时间。累积记录中另有一条零解释次数的 BRK；异常指令不改写成普通 JIT 运算。

这批补齐上述 VP9 解码机器码，包括：

- B/H/S/D 通用寄存器 INS（MOV 别名）及全部合法插入 lane。
- SHRN/RSHRN/SQXTUN/SQRSHRUN 及对应 `2` 形式。
- SRSHR/URSHR/SRSRA，并覆盖同族 URSRA、标量 D USHR。
- SADDL/SSUBL/UADDL/USUBL/SSUBW，并覆盖 SADDW；signed widening 与 unsigned 既有路径统一。
- SMULL/SMLAL/SMLSL 的向量、by-element 和高半部形式；indexed MUL、SQRDMULH。
- SQADD/UQADD/SQSUB/UQSUB、UABD、UMAX、CMHI、UHADD/URHADD、UADDLP。
- ST1–ST4 各元素宽度的 lane store，普通和立即数/寄存器 post-index，含寄存器列表回绕。

采集到的其它游戏主线程浮点回退不在本批 VP9 整数解码覆盖范围，不能宣称原神所有回退已清零。

## 实现要点

热点运算直接降低为 LSX；不通过调用解释器包装来实现“JIT 支持”。
饱和窄化将结果扩宽并与精确移位结果比较以计算 QC；SQRDMULH 使用宽乘法和
舍入饱和窄化，单独检测 min×min，且只将有效 lane 纳入 QC。
原解释器的饱和加减、窄化、舍入高位乘法补上累计 QC，并用 128 位中间值处理
64 位 signed/unsigned 加减边界，避免溢出和误饱和。

INS 仍作为部分写入排除出向量目的寄存器缓存；其它新向量结果通过 StoreV 写穿。
保留 `$s0`–`$s6`、`$vr4`–`$vr8` 缓存规则，不使用保留的 r21/TP/ART 线程寄存器。
每次 lane store 设访存恢复点，全部访存完成后才写回基址；TBI、SP 和别名行为有覆盖。

## 验证

- 1,949 项普通设备测试通过；默认跳过的跨 exec 缓存测试单独通过，共 **1,950 项**。
  fresh-exec 子进程 guest/host 地址均变化，缓存命中且 queued=0。
- 新增 220 项设备测试：216 个 oracle family、混合缓存区域、实际 1,417 编码全接受、
  不活动 lane/QC 累积标志、结构存储故障恢复。
- 34 项 LoongArch 汇编器测试通过，新增 LSX 编码由 LLVM 独立核对。
- GNU/LLVM 的 5,229 编码一致；ARM64 QEMU 独立执行 41,832 次。
  1,743 个合法变体分别以解释器、JIT 无寄存器映射、JIT 有映射三种模式与 oracle 对照。
- 完整模块构建成功，产品配置成功；没有构建或替换完整镜像。

第一次完整回归的四项失败已解释并处理：三个是运行器强制 monitor=0 与测试内部
切换实时属性冲突，最终运行器未设置该覆盖；另一项是旧 TBL 防误译测试假设 SADDL2/SSUBL2
没有 JIT，现改为验证它们的算术结果，同时保留 ADDHN2/SUBHN2 的拒绝检查。
最终结论以 `final-validation/` 为准，早期 `device-full.log` 不是最终候选结果。

## 指令专项性能

同一最终候选、IR 开启、独立进程关闭回退监控/持久缓存，CPU mask=1，三轮交替
JIT/解释执行取中位数。游戏仍运行，调度竞争可能影响绝对时间；没有视频 FPS 或整机
无退化结论。未将 JIT 与解释器不同迭代次数的最终 checksum 相等当作正确性依据；
正确性来自独立 oracle 与设备测试。

| 微基准 | JIT ns/指令 | 解释 ns/指令 | 倍数 |
| --- | ---: | ---: | ---: |
| general_vp9_filter | 0.6192 | 324.3104 | 523.76× |
| general_vp9_ins | 0.4462 | 50.4658 | 113.10× |
| general_vp9_multiply | 1.5374 | 171.5100 | 111.56× |
| general_vp9_narrow | 3.1446 | 187.5364 | 59.64× |
| general_vp9_rshrn | 0.7799 | 158.1965 | 202.84× |
| general_vp9_saturate | 3.5193 | 239.9857 | 68.19× |
| general_vp9_shift | 0.7915 | 229.5670 | 290.04× |
| general_vp9_sqrdmulh | 4.0238 | 233.9654 | 58.15× |
| general_vp9_store | 1.2995 | 75.4404 | 58.05× |

初版逐 lane 生成实现已被 LSX 实现替代：饱和窄化约 26.07→3.14 ns/指令，
SQRDMULH 约 41.06→4.02 ns/指令。对视频播放的实际改善需部署后用相同片段确认。

## 产物与后续

候选库 SHA-256：`79d7db313e49eef234fb32f62579dd2ef59b2bb1b247b6a1b8659ca9159b6d95`。

build ID：`00b84817dbb05375fca9ea2c1033ab76`。

本轮产物根目录：`logs/jit-vp9-coverage-20260924/`。

| 路径 | 内容 |
| --- | --- |
| `final-candidate/` | 库、测试、微基准与精确哈希 |
| `final-validation/` | 最终全套正确性、cross-exec 与测试哈希 |
| `oracle/` | GNU/LLVM 机器码、QEMU runner、结果及版本 |
| `assembler-final.log`、`build-final.log` | host 编码测试与构建结果 |
| `microbench-release/` | 最终专项性能原始结果、中位数及二进制哈希 |
| `before/`、`after/`、`delta.json`、`vp9-delta.json` | 视频期间原始快照和增量筛选 |
| `before-source/`、`this-turn-source.patch`、`source-change-manifest.json` | 修改前文件、本轮增量和源码哈希 |
| `device-final-state.txt` | 原神仍运行、旧部署哈希、monitor=1/boot=1 |

独立生成器与复现说明见 [tests/vp9-simd](../tests/vp9-simd/README.md)。
部署日志、归档清单、安装库监控探针及部署后正确性结果在 `deploy/`。
新记录按 `00b84817dbb05375fca9ea2c1033ab76` 筛选；旧 `f1527cf72e99fcc90462b6914b26aee7`
记录是部署前历史。回滚时用上述备份中的精确库路径，遵循 DEVICE.md。
当前 Git HEAD 不含全部 dirty source，不能单独重现候选。

部署验证期间 Waydroid 于 21:06:12 空闲自动冻结，首次安装库检查停在读取哈希并超时；
以 noctis 打开 full UI 后恢复 RUNNING，随后安装库探针、基线导出与状态检查均通过。
首次超时日志保留为 `deploy/installed-monitor-frozen-attempt.log`，不属于库崩溃。
