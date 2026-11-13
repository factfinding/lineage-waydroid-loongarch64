# 开发交接：2026-11-13

本文档是当前的交接入口，取代 `PROJECT_STATE_20261111.zh-CN.md`（保留为历史记录，其中第 4 节的待办仍然有效，下面注明了哪些已经完成）。
本轮细节见 `tests/fp-overhead-20261113/README.zh-CN.md`。

## 1. 设备当前状态

- 已部署的系统库仍是 `dc1c1514…`（Berberis `98074a52`），本轮**没有部署**。
- `berberis.native_fp`、`berberis.lazy_fpsr`、`berberis.host_mask_cache` 自 2026-11-11 22:57 起已持久化
  （`waydroid.cfg` 和 `waydroid_base.prop`），2026-11-13 设备重启后用 `getprop` 确认生效。
  备份：`/var/lib/waydroid/deploy-backups/20261111-225713-fp-switches/`。
- 候选库 `a52088ba…` 只放在容器的 `/data/local/tmp/tg-cand/`，通过 `LD_LIBRARY_PATH` 私有加载，供基准使用。
- 11-11 晚原神轻量采样 18.9 FPS（`dc1c1514`，三个开关全开，非原地 A/B）。

## 2. 本轮完成（Berberis 本地提交，未推送）

| 提交 | 内容 | 开关（默认关） |
|---|---|---|
| 1 | 边界测试固定关闭掩码缓存（设备持久打开属性后有两个用例失败） | 仅测试 |
| 2 | JIT 和提前安装的翻译参数由同一函数生成；原来提前安装漏了 `native_fp`、`lazy_fpsr` | 始终生效 |
| 3 | 标量结果用 `vxor`+`vextrins` 清零高位、向量结果直接写目标；浮点节点后保留 LBT 标志 | `berberis.fp_result_insert`、`berberis.lbt_across_fp` |
| 4 | FPCR 特殊模式检查预先算进 `$s6`，每个原生浮点操作一条 `bnez` | `berberis.fpcr_flag` |

完整档（14 个负载 × 3 轮），三个新开关全开相对已部署库 + 生产开关的几何平均耗时：
乘加合并组 0.882、向量组 0.867、标量组 0.888；宿主指令数在每个负载上都下降或持平。
正确性：`NativeFpTest` 21 项；设备完整套件 4393 项（默认开关和新开关全开两遍）0 失败。

## 3. 下一步（建议顺序）

1. **启用（需要用户确认）**：部署 `a52088ba`（按 DEVICE.md 只换库），再把 `fp_result_insert`、`fpcr_flag`、
   `lbt_across_fp` 像 `native_fp` 一样持久化；部署后应用冒烟测试（`tests/translation-gap-20261110/app-smoke.py`）。
2. **寄存器分配**（通用，收益最大的下一项）：lu 热区域 25% 样本在溢出槽访存，循环回边上约 20 个值在溢出槽之间轮换拷贝。
   回边合并 phi 与输入的溢出槽；把空闲的 `$s0`–`$s5` 加入可分配寄存器（`$s6` 已用作 FPCR 标志）。
3. 去掉每块一次的 FP 环境比较（在 `MSR FPCR` 时立即更新 FCSR），估计约 1%。
4. 11-11 交接第 4 节其余各项不变：浮点继续扩展（FRINT*、FCVTA*、估算类、FCCMP 等）、宿主调用、静态寄存器映射、
   AOT 后台降优先级、基准集补充。已完成：第 2 项（持久化）、第 3 项由本轮完整档覆盖了截至 `98074a52` 的版本（`cur`）。

## 4. 工作流程补充

- 基准前 `tests/fp-overhead-20261113/quiet.sh on`（停 AOT、停第三方应用和 Play 商店、`am kill-all`），结束后 `off`。
  Play 商店后台更新是系统应用，原流程停不掉，会占用一个多核。
- 基准变体都钉住全部开关（`cur`、`cand`、`insert`、`insflag`、`all`），不继承系统属性：设备上的持久属性已经打开了三个开关。
- 设备测试程序会读系统属性：依赖默认值的测试要像 `SignalScope` 一样显式固定开关。
- 热区域转储：`tests/fp-overhead-20261113/hotdump.sh`（用修正过进程选择的 `dump-hot-code.py`），分类：`classify_hot.py`。
