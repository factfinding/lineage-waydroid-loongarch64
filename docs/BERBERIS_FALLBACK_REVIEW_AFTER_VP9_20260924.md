# 2026-09-24 22:08 新部署后的回退分析

当前库 SHA-256 `79d7db313e49eef234fb32f62579dd2ef59b2bb1b247b6a1b8659ca9159b6d95`，
build ID `00b84817dbb05375fca9ea2c1033ab76`。设备 RUNNING，boot completed=1，
monitor=1，宿主 boot ID 未变，采集时 crash buffer 为空。仅导出和离线分析，未启动/停止 App、
清理记录、修改属性或部署库；监控继续开启。

## 统计口径与完整性

与 `logs/jit-vp9-coverage-20260924/deploy/initial-records-compressed/raw/` 比较，
按 `(app, build_id, pid, uid, started_ns)` 去重，同进程逐计数器减基线；新进程采用留存累计值。
29 份进程记录、15 个包，21 个进程匹配基线，8 个为新身份。
Instagram 的 3 个基线进程已不再保留，不能将其后续执行视为零；进程文件滚动覆盖与
监控表 dropped 是不同机制。未检测到计数器下降或解析错误，导出返回码 0。

新增解释尝试 **1,084,084,262** 次，JIT 拒绝事件 7,428 次，cached-entry 905,896,253 次，
interpreter-only=0；共 1,327 个发生任意计数增量的机器码，其中 1,266 个有解释次数，
其余 61 个只有其它证据增量。按本报告形态分组为 90 项，不能等同 90 类都缺少 JIT。
dropped=0；主动跳过的 cold/companion 事件增量为 8,501,407,702，不能算成记录丢失。
在线导出不是原子快照，加上已覆盖进程，所有增量均是保留证据的下界。

## 按 App

| App | 新增解释次数 | JIT 拒绝次数 |
| --- | ---: | ---: |
| `com.miHoYo.Yuanshen` | 1,080,883,128 | 6,782 |
| `com.tencent.mobileqq` | 2,169,501 | 72 |
| `com.google.android.gms` | 897,510 | 315 |
| `com.instagram.android` | 126,939 | 141 |
| `com.google.android.youtube` | 3,339 | 70 |
| `com.facebook.katana` | 1,831 | 21 |
| `com.google.android.googlequicksearchbox` | 1,165 | 7 |
| `com.android.vending` | 791 | 20 |
| `com.google.android.apps.maps` | 58 | 0 |

原神占新增解释次数 99.7047%。QQ 的 2,169,501 次中，1,977,674 次为 SVC，
其余主要是 UMINP（182,433）；Google Play 服务以 MRS/MSR NZCV（合计 853,564）为主。
SVC 是系统调用边界，不列为普通算术指令覆盖缺口。后台服务也会产生记录；没有增量
不代表用户未启动应用或应用运行成功。原神四份留存记录中主量来自 PID 5809。

## 热点与源码核对

| 形态组 | 新增解释次数 | 不同机器码 |
| --- | ---: | ---: |
| FCMLT | 185,856,116 | 31 |
| FCMGT | 135,475,436 | 147 |
| FNMUL S | 126,115,284 | 117 |
| SQSHL | 86,094,072 | 2 |
| FRSQRTS | 79,683,554 | 54 |
| FRECPS | 59,602,215 | 109 |
| FMLA | 57,047,647 | 122 |
| FADDP | 54,264,655 | 53 |
| FRSQRTE | 46,217,588 | 52 |
| LDPSW | 42,180,566 | 85 |
| LDR | 30,639,523 | 30 |
| FABS | 25,351,543 | 6 |
| SVC | 18,379,047 | 1 |
| ABS | 16,907,031 | 2 |
| UCVTF V.2S | 12,206,709 | 4 |
| SMIN | 10,523,374 | 8 |
| CMLT | 9,810,378 | 22 |
| FABD | 8,959,550 | 35 |
| FCMGE | 6,818,944 | 20 |
| FRINTM | 6,552,521 | 39 |
| CMGT | 6,338,247 | 19 |
| UMINV | 6,084,718 | 4 |
| FMAXP | 5,882,298 | 6 |
| FCVTMS | 5,128,492 | 33 |
| UMAXV | 4,850,957 | 11 |
| FMLS | 4,629,183 | 10 |
| FCVTAS | 3,991,063 | 8 |
| FRINTZ | 3,838,261 | 11 |
| FNEG | 3,834,275 | 7 |
| FRINTP | 2,976,081 | 13 |
| SMAX | 2,627,500 | 9 |
| FSQRT V.4S | 1,888,118 | 1 |

前九组（FCMLT、FCMGT、FNMUL S、SQSHL、FRSQRTS、FRECPS、FMLA、FADDP、FRSQRTE）
合计占全部解释尝试约 76.60%。这里只按出现频率排列，不代表 CPU 时间比例或可获得的加速。

核对 `lite_translator/arm64_to_loongarch64/lite_translate_region.cc` 的当前分派及实现：

- FCMLT 零比较无对应 lowering；FCMGT 目前匹配 4S，新记录有 2S 和 scalar S 形态。
- Scalar FNMUL 的 operation=8 被 `TranslateScalarFpBinary` 的 operation>7 拒绝。
- FRECPS/FRSQRTS/FRSQRTE 没有对应 lowering；已有 FRECPE 4S 不覆盖这些指令。
- FMLA 已有 4S/vector/indexed，记录热点是 2S，不能用助记符同名认定已支持。
- FADDP 已有 2S，热点是 4S 与 scalar reduction；FABS 已有 4S，记录为 2S。
- SQSHL V.4S 变量饱和移位仍是缺口，两个编码贡献 86,094,072 次解释。
- LDPSW 的 opc=1 被 pair translator 拒绝；LDR B 立即数形态未包含于 SIMD load/store，
  LDR H 的 register-offset 形态也没有被当前 handler 接受。这些不是所有 LDR 都不支持。

其余低频组仍须逐个核对编码、区域限制和语义慢路径；未据统计直接改源码。
推荐下一批先补数学热点的完整合法宽度/向量形态，同时补 LDPSW、SIMD B/H 访存缺口。
浮点估计/步进、比较、饱和运算需要独立验证 FPCR/FPSR、NaN/FZ/QC 和不活动 lane。

## 上一批 VP9 对照

将上次 VP9 筛选的 **1,417 个具体机器码** 与本次全部留存记录（含零解释计数的拒绝记录）
相交，结果为 **0**。本次没有观察到这批旧编码再次回退。
这支持上一批覆盖已生效，但不能单凭没有记录证明同一视频片段被完整重放，也不是视频 FPS 验证。
当前主量来自另一批浮点/整数数学和访存形态，不能说整个原神已无回退。

## 证据

本地目录 `logs/fallback-review-20260924-2208/`：

- `snapshot/profiles.tar.gz`、`snapshot/raw/`：原始导出。
- `snapshot/current-build/report.json`、`instructions.csv`：累计完整机器码、反汇编、示例 PC。
- `analysis.json`、`analysis.txt`：按进程减基线后的 App/形态/机器码增量及覆盖限制。
- `device-state.txt`：监控/启动属性与 crash buffer。
- `collect.py`、`analyze.py`、`write-report.py`：本次采集与分析过程。
