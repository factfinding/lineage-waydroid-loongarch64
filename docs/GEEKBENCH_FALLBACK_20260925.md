# Geekbench 新回退记录（2026-09-25 16:28 CST）

更新：本文的 7 类/23 编码已于 17:07 补齐并部署，见 [实现与部署报告](BERBERIS_GEEKBENCH_COVERAGE_20260925.md)。下文保留部署前采集证据。

当前库 SHA-256 `b54600f6da72eb100413d6aced7d56eff47c17af1322adab1a1ae2356fae3bcd`，
build ID `10f5ced967cfe2984b2cc207b1149029`。监控=1；容器 99855，zygote/system_server 207/455。

前台包 `com.primatelabs.parkdale`，Activity `com.primatelabs.geekbench.HomeActivity`；
versionName=7.1.0，ARM64，PID 10067。本轮仅只读采集，没有启动/停止应用或修改设置。

发现 **7 类、20 个普通编码** 有 JIT 拒绝证据；其中 **19 个实际解释执行**，
**累计 40,576,864 次**。另一个 SADDLP 编码 `0x4e602862` 只有 1 次拒绝、0 次解释。
这些编码来自 Geekbench 新进程，14:34 基线没有该身份。次数是该进程留存累计，
不是本次采集几秒内的增量，更不是 CPU 时间或预计加速比例。

| 指令组 | 编码数 | 实际解释次数 |
| --- | ---: | ---: |
| SRI | 1 | 14,893,663 |
| ADD（SIMD scalar D 整数加法） | 2 | 11,247,422 |
| SADDLP | 3 | 6,816,808 |
| SRSHL | 5 | 3,869,908 |
| SADDLV | 1 | 3,410,318 |
| UABDL | 6 | 200,162 |
| SABA | 2 | 138,583 |

Geekbench 另有 SVC 59,948 次、MSR FPCR/FPSR 1,662 次解释，分开列为运行时边界，
不计入上述普通编码。所有普通编码的来源均为该包。

本次导出 64 份新旧记录，筛选当前 build 后 52 个身份/18 包，dropped=0，解析错误=0。
相比 14:34 基线匹配 11 个身份，计数下降=0；旧身份可能被每包四份的留存限制覆盖。
Geekbench dropped=0、skipped=372,318,072；skipped 是冷路径/伴随事件过滤，不是丢记录。
在线采集不是原子快照，结果只代表当前留存的已覆盖路径。

证据目录：`logs/fallback-geekbench-20260925-1628/`。
`snapshot/profiles.tar.gz` 保存原始导出，`analysis.json` 保存按身份扣基线结果，
`ordinary-gaps.json` 保存可用于下一轮覆盖的具体编码/计数，`state.txt` 保存应用版本和设备状态。

## 16:38 复查

比 16:28 新增 3 编码（SADDLV 0x4eb03821；SADDLP 0x4e602883、0x4e602842），
仍为 7 类，普通编码总数 23。新增普通解释 287,461,635 次，累计 328,038,499 次。
52 个身份全部匹配，dropped=0、计数下降=0。未修改或部署。
完整增量及新编码在 `logs/fallback-geekbench-20260925-next/REPORT.md`。
