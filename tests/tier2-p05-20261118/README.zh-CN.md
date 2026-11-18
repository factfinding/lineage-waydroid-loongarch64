# 第二层 P0 / P0.5：内核基线、编译耗时和宽热区域（2026-11-18）

方案见 `docs/BERBERIS_SECOND_TIER_PLAN_20261118.zh-CN.md`。

## 候选库

- **P0**（`tg-p0`，库 `6be2c4ca`，Berberis `a83fdef1`）：在 `a0b36c40` 上加只在诊断时生效的统计：
  - `compile-hist`：编译耗时按客户机区域大小分桶；
  - 代码池大小，以及被升级替换、被失效的代码量；
  - perf map 里热升级的代码改名 `hot_la64`。
- **P0.5**（`tg-p05`，库 `5eaa7be7`）：再加开关 `berberis.wide_hot_regions`。

两者都放在容器的 `/data/local/tmp`，系统库不动。基准用 `scripts/run-native-translation-bench.py`，三种构建，每种 3 轮，带 perf stat，设备空闲时运行（`quiet.sh on`）。

## P0：统计代码不影响性能；四个转换开关的收益

基线 `cur8` 是部署库 `23986649` 加生产开关。数字是相对 `cur8` 的耗时比，小于 1 表示更快。

| 构建 | p0（转换开关关） | p0conv（转换开关开） |
|---|---|---|
| contract | 0.996 | 0.992 |
| vector | 0.998 | 0.998 |
| scalar | 0.998 | **0.973**（lu 0.855，sor 0.890，fft 0.924） |

- 统计代码不影响性能。
- 四个转换开关（`native_fp_round/fixed/ucvtf64/vconvert`）没有超过 1.4% 的回退，可以部署。
- 原始数据见 `p0/bench-*-summary.txt`。

## P0.5：宽热区域变慢，保持关闭

相对 `w0`（宽区域关，转换开关开）：

| 构建 | w1 几何平均 | 最差 | 最好 |
|---|---|---|---|
| contract | 1.001 | montecarlo 1.109 | IndirectAddressing-flt 0.947 |
| vector | 1.006 | montecarlo 1.112 | IndirectAddressing-flt 0.957 |
| scalar | 1.019 | montecarlo 1.127；bullet-ragdolls 1.097（指令数多 21%） | fft 0.987 |

- 溢出的值从 326 个增加到 1056 个，热升级的编译时间多了 35%。
- 区域变大以后，出口要带出更多状态，寄存器压力也更大，和当初 `region_tails` 的情况一样。
- 结论：只放大区域没有用，第二层必须改结构。

## 热升级的编译耗时（诊断轮，scalar 构建，`w0prof`）

- 每个线程累计 256 次热升级，共 421 ms，平均每次约 1.6 ms，都在执行线程上同步完成。
- 分阶段：寄存器分配（`optimize_ns`）210 ms，约 50%；发射 160 ms，约 38%；解码 33 ms；安装 6 ms。
- 按客户机区域大小（次数 / 平均 µs / 最大 µs）：

| 大小 | w0 | w1（宽） |
|---|---|---|
| ≤64 B | 8 / 615 / 2673 | 9 / 553 / 2663 |
| ≤128 B | 8 / 1766 / 4852 | 8 / 2519 / 10137 |
| ≤256 B | 4 / 3444 / 6400 | 3 / 2456 / 2899 |
| ≤512 B | 6 / 6536 / 8438 | 3 / 11509 / 15269 |
| ≤1 KiB | — | 4 / 13833 / 23574 |

- 区域大小翻倍，耗时涨到 2–3.4 倍，明显超线性，对应方案里提到的着色简化阶段的平方复杂度。函数级区域（P1）之前必须先解决这个问题。
- 代码池：约 276 KB 里有 22 KB（约 8%）是被热升级替换掉、已经不会再进入的冷代码。内核程序规模小，app 的情况要等部署后再测。
- 原始日志见 `prof-*-logcat.txt`（每个线程在第 2 的幂次次编译时打印一次累计值）。

## 设备测试

完整设备测试：共 4454 项，4431 项通过，跳过 23 项，0 项失败。新增 `UnifiedNativeTest.WideHotRegionsCoverTwiceTheClassicWindow` 和 `TranslationCodeStatsTest.CountsSupersededAndInvalidatedHostCode`。
