# Geekbench 7 回退与 FZ 模式下的原生浮点（2026-11-14）

## 结论

- 2026-11-14 在已部署的 `a52088ba` 上跑的 Geekbench 7.1（08:13–11:00，设备 07:59 刚重启，翻译缓存是冷的）：
  单核 52、多核 226。11-03 是 64 / 213。https://browser.geekbench.com/v7/cpu/876468
- 子项两极分化。相对 11-03：Photo Editor 7.7 倍、Ray Tracer 3.2 倍、HTML5 1.43 倍；
  Structure from Motion 0.17、Video Player 0.30、HDR 0.34、Audio Encoder 0.37、
  Game Physics 0.43、Asset Compression 0.44、Photo Library 0.47。完整表见 `geekbench-history.txt`。
- 原因：Geekbench 的部分负载会打开 FPCR.FZ（`libgeekbench.so` 里有 11 处 `msr FPCR`，
  其中几处是 `orr #0x1000000` 后写入，见 `libgeekbench-fpcr-writes.txt`）。
  从 11-11 起，原生浮点路径只要 FPCR 有 FZ/DN/FIZ/AH/NEP 中任何一位，每个操作都走精确慢路径，
  而且原生形状匹配后就不会再尝试旧的带守卫快路径。这不只影响 Geekbench：音频、图像、物理引擎打开 FZ 很常见。

## 实测（`fz_probe.c`，ARM64 客户机，ns/元素，向量循环 / 标量依赖链）

| 配置 | FZ 关 | FZ 开 |
|---|---|---|
| 已部署 `a52088ba`（生产开关） | 0.64 / 4.56 | **26.4 / 30.5** |
| 候选库，`fp_special_fallback=0` | 0.64 / 4.55 | 26.2 / 30.5 |
| 候选库，`fp_special_fallback=1` | 0.64 / 4.18 | **4.19 / 6.22** |
| 关掉原生浮点（11-11 之前） | 3.46 / 8.13 | 4.21 / 6.60 |

## 修复：Berberis `a64c0497`，开关 `berberis.fp_special_fallback`（需要 `native_fp`，默认关）

- 原生路径的特殊 FPCR 分支改去冷区的旧带守卫快路径，前提是只有 FZ 和/或 DN。
  FIZ/AH/NEP 仍走精确路径，因为它们会改变普通数值的结果，NEP 还会改变标量结果的高位，旧路径没有处理。
  热路径不变，仍是一条 `bnez`。
- 旧路径可能先在宿主上算一次，再放弃改走精确路径，在宿主 FCSR 里留下客户机 FPSR 没有的标志。所以：
  - 懒惰 FPSR 区域在特殊 FPCR 下从出口退出时，直接清除宿主标志，不再折叠。此时所有浮点节点都走了实时更新 FPSR 的路径，客户机 FPSR 已经精确。
  - 写 FPCR 的区域不启用懒惰 FPSR，保证区域内 FPCR 不变。
  - `MSR FPCR` 时清除宿主标志，防止残留被带到之后恢复正常模式的懒惰区域里。
- 旧路径在 FZ、FZ|DN、RZ 下的正确性，已经由 `UnifiedNativeTest.FloatingPointMatchesIndependentQemuOracleAndRestoresHostFcsr`（QEMU 参考）覆盖。

## 验证

- `NativeFpTest`：在 FZ、DN、FZ|DN、AH 下打开回退，覆盖即时与懒惰 FPSR、带 `$s6` 与从 ThreadState 读 FPCR 两种情形，
  结果和 FPSR 都与精确路径逐位一致；序列测试也以这些 FPCR 作为入口值。
- 设备完整套件：4397 项，4374 通过，23 项需显式开启的跳过，0 失败（默认开关、打开回退各一遍）。
- 不开 FZ 时（乘加合并组，14 个负载 × 3 轮）：回退开对回退关的几何平均 1.004，最差 1.020，
  宿主指令数完全相同（`fallback-full-contract-summary.txt`）。

## 待办

- 部署候选库并持久化 `berberis.fp_special_fallback=1`（需要用户确认），然后重跑 Geekbench（约 2.8 小时，最好等 AOT 重建完再跑）。
- 更进一步：FZ 下也走原生运算，只对非规格化的输入和结果加守卫，代价应该远低于旧路径（约 4 ns 对比原生的 0.64 ns）。
  难点在于懒惰 FPSR 下放弃一次运算会留下多余的 IXC 标志。
