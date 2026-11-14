# 开发交接：2026-11-14

本文档是当前的交接入口，取代 `PROJECT_STATE_20261113.zh-CN.md`（保留为历史记录）。
本轮细节见 `tests/gb7-fz-20261114/README.zh-CN.md` 和 `tests/regalloc-20261114/README.zh-CN.md`。
开发机地址已改为 `192.168.5.16`。

## 1. 设备当前状态

- 已部署的系统库：`a52088ba…`（Berberis `65c89540`，2026-11-13 22:20 部署）。
  持久开关：`unified_native`、`native_fp`、`lazy_fpsr`、`host_mask_cache`、`fp_result_insert`、`fpcr_flag`、`lbt_across_fp`。
- **已部署的库在 FZ 模式下有严重性能问题**：打开 FPCR.FZ 的代码，每个原生浮点操作都走精确慢路径，
  比关掉原生浮点还慢 5～6 倍。Geekbench 7 有几项因此掉到 0.17～0.47 倍（11-14 跑分：单核 52、多核 226）。
  修复在下面的候选库里，**还没部署**。
- 候选库 `78b6b2b1…`（Berberis `6721b7c5`）只放在容器的 `/data/local/tmp/tg-ra2/`，由基准通过 `LD_LIBRARY_PATH` 私有加载。

## 2. 本轮完成（Berberis 本地提交，未推送）

| 提交 | 内容 | 开关（代码里默认关） | 建议 |
|---|---|---|---|
| `a64c0497` | FZ/DN 下原生浮点改走冷区的旧带守卫快路径；懒惰区域在特殊 FPCR 下退出时清除宿主标志，不再折叠；写 FPCR 的区域不启用懒惰 FPSR；`MSR FPCR` 时清除宿主标志 | `berberis.fp_special_fallback` | **启用**（修复回退） |
| `6721b7c5` | 溢出槽合并；`$s0`–`$s5` 加入可分配寄存器；寄存器分配度量测试 | `berberis.spill_slot_coalescing`、`berberis.callee_saved_gprs` | 启用前者；后者先关 |

关键数据：
- FZ 小程序（ns/元素，向量 / 标量）：FZ 开时从 26.2 / 30.5 降到 4.19 / 6.22，FZ 关时不变（0.64 / 4.18）。
- 不开 FZ 时，回退开关没有影响：几何平均 1.004，宿主指令数相同。
- 溢出槽合并的完整档：乘加合并 / 向量 / 标量组 0.987 / 0.987 / 0.996，lu 0.85。
- `callee_saved_gprs`：0.991 / 0.984 / 0.987，但 sparse 在三组里都慢 9～10%（热内层回边多出两条 `move`）。
- 正确性：设备完整套件 4400 项，4377 通过，23 项需显式开启的跳过，0 失败（默认开关、新开关全开各一遍）。

## 3. 下一步（建议顺序）

1. **部署（需要用户确认）**：按 DEVICE.md 部署 `78b6b2b1`，持久化 `berberis.fp_special_fallback=1` 和 `berberis.spill_slot_coalescing=1`，
   然后做应用冒烟测试。等 AOT 重建完，再在空闲设备上重跑 Geekbench 7（约 2.8 小时）。
2. **热回边合并**：分配器按边的执行频率（循环深度）合并拷贝，内层回边优先，然后重新评估 `callee_saved_gprs`。
3. **IR 顺序**：后增量寻址和 `subs` 计数器把写回排在使用旧值之后，消掉回边上循环变量的搬运。
4. **FP 环境比较**：在 `MSR FPCR` 时就更新 FCSR，去掉每个块一次的比较。
5. **FZ 原生化**：FZ 下也走原生运算，只对非规格化的输入和结果加守卫。
6. 11-11 交接里其余各项不变：浮点继续扩展、宿主调用、静态寄存器映射、AOT 降优先级。

## 4. 工作流程补充

- 基准变体：`cur2`（已部署库 + 生产开关）、`racand`/`coal`/`callee`/`ra`（`tg-ra`）、`fzoff`/`fzon`（`tg-fz`）。
  每个变体都钉住全部开关，避免受设备上持久属性的影响。
- 度量测试 `RegisterAllocationQuality` 按边统计拷贝，但各边权重相同。sparse 的例子说明，看结果时要结合边的执行频率。
- 设备重启后，`waydroid.prop` 会根据配置重新生成，七个开关都会生效。
