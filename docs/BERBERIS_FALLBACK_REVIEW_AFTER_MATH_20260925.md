# 2026-09-25 11:12 数学批次部署后回退复查

设备仍运行 SHA-256 `5599f2fc4149c3aeedc00da8968d3215a6d6431db88d2954e4d7a9ee2a50dd83`，
build ID `052a02bf52ff24b2d3eee948243008ae`。session/container RUNNING，boot completed=1，
IR、代码缓存、预热、全应用 monitor 均为 1，crash buffer 为空。
本轮仅导出记录和离线核对源码，没有启动/停止应用、清理记录、部署或修改运行属性。

## 结果

仍发现 **4 类、6 个普通指令编码**，合计 **39,151 次**新增解释尝试：

| 应用 | 具体指令形态 | 新增解释次数 | JIT 拒绝次数 |
| --- | --- | ---: | ---: |
| 原神 | `SSRA v0.2s, v1.2s, #24` | 34,730 | 3 |
| Google Play 服务 | `SLI V.4S`，3 个编码，移位 #7/#12 | 2,684 | 24 |
| Chrome | `SDOT v7.4s, v17.16b, v16.4b[0]` | 1,733 | 3 |
| Facebook | `REV16 v0.8b, v0.8b` | 4 | 2 |

原神留存解释增量为 23,722,342 次：SVC 23,678,034、SSRA 34,730、IC 4,800、DC 4,776、ISB 2。
因此原神仍有普通指令回退，本次观察到的是 SSRA 2S 形态；SSRA 占其留存解释次数约 0.1464%。
上次数学批次覆盖的 **1,317 个具体普通编码与本次全部记录相交为 0**，没有观察到它们再次回退。
这支持旧缺口覆盖生效，但不证明已重放全部旧路径，也不能把两轮不同时长/场景的次数直接作为加速率。

新增解释总数 26,372,132，其中 SVC 26,322,195，占 99.8106%；普通缺口 39,151，占 0.14846%。
其余为 IC 5,195、DC 5,201、ISB 390。SVC 是系统调用边界，IC/DC/ISB 是缓存维护/同步边界，
单独列出；BRK/GCS 仅有拒绝证据，没有解释计数增量，不将它们当成普通算术热点。

## 当前源码核对

核对 `lite_translator/arm64_to_loongarch64/lite_translate_region.cc`：

- SSRA：已有 USRA、SRSHR/URSHR、SRSRA/URSRA，当前分派未覆盖不舍入的有符号 SSRA。
- SLI：已有 SHL、USHR、SSHR；它们不等同保留目的位的 shift-insert，三个 SLI 编码不在当前 lowering 中。
- SDOT：本次是 indexed dot-product，当前没有对应分派，不能用普通 indexed MUL/MLA 代替。
- REV16：已有 SIMD REV32/REV64；REV16 的字节组交换未覆盖。
- ISB：已有 DMB/DSB lowering，ISB 仍走运行时边界，不能视为已有 DSB 或随意当 NOP。

六个普通编码都有实际 JIT 拒绝计数，SSRA/SLI/SDOT 同时有 cached-entry 证据；
Facebook REV16 只有 4 次解释和 2 次拒绝，频率很低。按本次次数，下一批优先 SSRA，再补 SLI、SDOT、REV16。
本轮未修改翻译器、未新建测试或构建。

## 统计口径与完整性

按 `(app, build_id, pid, uid, started_ns)` 去重并逐计数器扣除部署初始基线：
`logs/jit-math-coverage-20260924/deploy/initial-records-compressed/raw/`。
37 个留存进程、17 个包；10 个基线身份均保留，另有 27 个新身份。
18 个不同机器码有计数增量，其中 11 个有解释计数、7 个只有其它证据。
JIT 拒绝增量 1,831，cached-entry 26,307,238，interpreter-only=0。
没有计数器下降、解析错误或导出错误，dropped=0；skipped 增量 231,355,748 是主动跳过的事件。
每包最多保留四份文件，即便全部初始身份仍在，也不能排除中途新进程已被覆盖；
在线导出不是原子快照，统计是留存证据下界，不是完整执行普查，也不是 CPU 时间或 FPS。

## 全部应用

| 包名 | 新增解释次数 | JIT 拒绝次数 |
| --- | ---: | ---: |
| `com.miHoYo.Yuanshen` | 23,722,342 | 200 |
| `com.tencent.mobileqq` | 2,422,852 | 117 |
| `com.instagram.android` | 125,603 | 78 |
| `com.google.android.gms` | 36,696 | 361 |
| `com.android.chrome` | 29,420 | 320 |
| `com.google.android.youtube` | 17,645 | 334 |
| `com.facebook.katana` | 4,385 | 62 |
| `com.google.android.apps.maps` | 4,186 | 140 |
| `com.android.vending` | 2,293 | 67 |
| `com.google.android.googlequicksearchbox` | 1,619 | 20 |
| `com.google.android.tts` | 1,291 | 27 |
| `com.twitter.android` | 1,171 | 29 |
| `com.google.android.gm` | 853 | 22 |
| `com.google.android.projection.gearhead` | 626 | 18 |
| `com.google.android.apps.wellbeing` | 448 | 15 |
| `com.google.android.verifier` | 382 | 13 |
| `com.google.android.setupwizard` | 320 | 8 |

## 证据

工作区 `logs/fallback-review-20260925-1112/`：原始压缩导出和 raw 文件在 `snapshot/`；
完整反汇编和累计计数在 `snapshot/current-build/`；增量在 `analysis.json`、`analysis.txt`，
六个普通编码在 `ordinary-gaps.json`，运行状态在 `device-state.txt`。
`collect.py`、`analyze.py`、`write-report.py` 保留本次采集与分析过程。监控继续开启。
