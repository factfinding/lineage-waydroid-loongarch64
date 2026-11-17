# 倒数估算与牛顿迭代（2026-11-17）

接 `tests/gb7-profile-20261116/`。Geekbench 7 的采样里，落在含 FRECPE/FRSQRTE 的代码区的比例：单核 Audio Encoder 16.3%，Photo Library 单核 4.0%、多核 4.7%，其他项基本没有。libgeekbench 里静态有 frecpe 1013、frsqrte 2893、frecps 2002、frsqrts 3260 条。

典型用法是先用 FRECPE/FRSQRTE 取约 8 位精度的估算值，再做两步 FRECPS/FRSQRTS 牛顿迭代。部署库 `0402c206` 里这四条在统一区域中全部走精确的逐通道路径，整套写法比直接 `fdiv` + `fsqrt` 慢 8 倍。

## 探针

- `estimate_probe.c`：4096 个元素，测五种写法的 ns/元素，打印结果相对精确值的最大误差（float ulp）和结果位的校验和。
  - rsqrte + 2 frsqrts；
  - recpe + 2 frecps；
  - 只有 rsqrte；
  - 只有 recpe；
  - 1/sqrt（div、sqrt）。
- `run-probe.sh` 经 `berberis_program_runner_arm64` 运行，生产开关全部钉住，绑在 CPU 0。
  - 可选参数是容器内的私有库目录，环境变量 `EXTRA` 可以追加开关。
  - 候选库只放在 `/data/local/tmp/tg-estimate/`，系统库不动。
- `bench.txt`：两轮完整输出。测量时设备上有应用在跑，负载约 4，第二轮噪声较大。

## 两个开关（Berberis `89db3bb4`）

### `berberis.native_fp_step`（默认关闭，参与缓存键，结果精确）

- FRECPS 算 `2 - a*b`，FRSQRTS 算 `(3 - a*b)/2`。ARM 都是先把第一个操作数取反（NaN 的符号也翻转），再只舍入一次。
- 原生实现是一条宿主 FMA：FRECPS 用 `-a`；FRSQRTS 用精确减半的 `-a/2` 和 1.5。
- 以下通道在执行任何宿主浮点运算之前，用 FCLASS 检出后走精确路径：
  - 0 × ∞（不论顺序和符号）：ARM 返回 2.0 或 1.5，不报异常；
  - FRSQRTS 中不能精确减半的被乘数：非零且有偏指数小于 2；
  - 不开 `fast_nan` 时 FRSQRTS 的 NaN 操作数：减半会先把 sNaN 变成 qNaN，改变 NaN 的选择。
- FRECPS 的加数不可能是 NaN，所以 NaN 选择本来就和 ARM 一致。

### `berberis.fast_estimate`（默认开启，参与缓存键，不精确）

- FRECPE/FRSQRTE 直接用宿主的全精度 `vfrecip`/`vfrsqrt`。3A6000 没有 LA v1.1 的 `frecipe`，基础指令集里也没有 8 位估算指令。
- 0、∞、负数和 NaN 输入的结果与 ARM 相同，DZC/IOC 也相同。
- 普通输入的结果比 ARM 的估算值更准，但位模式不同。测试里与 ARM 估算值的最大相对差是 0.33%，在 ARM 估算本身的误差之内。
- FPSR 可能额外出现 IXC；结果接近范围边界时还可能出现 UFC/OFC。
- 设置方式：
  - `berberis.fast_estimate=0` 恢复 ARM 估算值；
  - `berberis.fast_estimate.<小写包名>` 按应用覆盖；
  - 不设置或为空表示开启，系统 AOT 也一样。
- waydroid-desktop 0.6.0（`29250b3`）在 浮点精度 面板加了 倒数估算 一行。每个应用的 浮点 一栏（跟随/快速/精确）同时设置 FZ、NaN 和倒数估算三项。

## 结果（候选库 `ba20b063`，ns/元素，两轮）

| 写法 | 部署库 | 候选库，两开关都关 | 只开 step | step + estimate | 只开 estimate |
|---|---|---|---|---|---|
| rsqrte + 2 frsqrts | 30.4 / 33.1 | 32.4 / 37.5 | 12.8 / 18.2 | 7.1 / 7.1 | 28.6 / 27.6 |
| recpe + 2 frecps | 32.3 / 31.7 | 28.1 / 29.6 | 11.7 / 19.0 | 3.3 / 3.0 | 24.3 / 23.5 |
| 只有 rsqrte | 9.2 / 7.8 | 7.3 / 8.4 | 7.0 / 12.2 | 4.0 / 3.5 | 3.7 / 3.6 |
| 只有 recpe | 7.7 / 8.1 | 8.8 / 9.0 | 8.8 / 14.7 | 1.8 / 1.8 | 2.0 / 1.8 |
| 1/sqrt（div、sqrt） | 4.0 / 4.5 | 3.9 / 4.3 | 3.9 / 4.2 | 3.8 / 3.8 | 3.7 / 3.9 |

- 只开 `native_fp_step` 时，所有结果的校验和与部署库完全相同：结果逐位一致。
- 两个开关都开时，牛顿迭代的写法快 4.5 到 10 倍，最终结果也更接近精确值：
  - rsqrt 最大误差从 1.78 ulp 降到 0.96 ulp；
  - 倒数从 1.41 ulp 降到 0.66 ulp。
- 宿主的 `vfrsqrt` 本身就和 div + sqrt 一样慢，所以剩下的时间主要是它。

## 正确性

- `NativeFpTest.*` 共 33 项全部通过。新增的几项：
  - `NativeFpStepMatchesExactPath`、`NativeFpStepProductionMatchesExactPath`：10 种形式（标量 s/d，4s、2d、2s），8 种 FPCR，各 4096 组输入，其中一半的乘积接近 2 或 3（结果极小、有相消）。结果逐位一致，FPSR 没有任何差异。
  - `NativeFpStepFastNanDiffersOnlyInNan`：12 万多个 NaN 通道仍是 NaN，其余逐位一致。
  - `FastEstimateWithinArmEstimateError`：10 种形式，6 种 FPCR，各 4096 组输入。14 万个特殊通道完全相同，18.7 万个普通通道与 ARM 估算值相差不超过 2^-7，FPSR 除 IXC/UFC/OFC 外完全相同。
- 完整设备测试：共 4450 项，4427 项通过，跳过 23 项，0 项失败。
- 第一版有一个问题：64 位向量的估算会清零高半部，`vfrecip(0)` 因此多报 DZC。现在改成复制低半部，高半部只会报出客户机本来就有的标志。

## 部署（2026-11-17 23:01，用户批准）

- 库 `23986649`（Berberis `89db3bb4`，同时包含 `35bccfd7` 和 `125878d6`）。
- `berberis.native_fp_step = 1` 写入 `waydroid.cfg` 和 `waydroid_base.prop`，持久化开关共 20 个。`fast_estimate`、`fast_nan`、`fz_ignore` 不设置，即默认开启。
- waydroid-desktop 0.6.0 覆盖安装 0.4.1。
- 备份：`deploy-backups/20261117-230119-fp-estimate/`（库 `0402c206` 和部署前的两个配置文件）、`deploy-backups/20261117-230119-native-fp-step-switches/`。
- 检查：启动 79 s，zygote64/system_server 已映射新库，崩溃缓冲区为空。部署后探针的校验和与“step + estimate”一致（`post-deploy-probe.txt`，当时开机后负载约 28，耗时偏高）。
- 部署脚本和日志在 `deploy/`。
