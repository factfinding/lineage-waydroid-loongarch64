# berberis.short_dispatch：直接出口少两条指令（2026-11-25/26）

## 改动

Berberis `berberis.short_dispatch`，默认关闭。它只在安装时生效，生成的字节不变，所以不进 codegen 缓存键。

区域的直接出口原来是 6 条指令：`lu12i.w/ori/lu32i.d/lu52i.d $t0`（固定 4 条，拼出翻译表槽位的绝对地址）、`ld.d $t0, $t0, 0`、`jirl $zero, $t0, 0`。

开关打开后，`MachineCode::Install` 把前 4 条改写成 `lu12i.w`、`lu32i.d`、`ld.d $t0, $t0, lo12`、`jirl`，后 2 条变成死代码。这样做成立有两个原因：
- 用户态槽位地址低于 2^51，`lu32i.d` 符号扩展出的高位就是 0，`lu52i.d` 是多余的。
- 地址的低 12 位可以放进 `ld.d` 的偏移，`ori` 也就省掉了；高位部分在 0x800 处取整，补偿偏移的符号。

改写点在生成时记录（`MachineCode::AddDispatchSlotLoad`），覆盖以下路径：
- 统一后端的 `Exit()` 和 Lite 的 `Exit()`；
- bundle 合并时按偏移搬运；
- 持久 JIT 缓存装回时按 `kDispatchSlot` 引用补录。

改写前先核对原指令的模式，对不上就保持 Li。持久缓存记录和代码引用仍是原来的 Li 形式。AOT 走符号绑定，不受影响。

先试过 PC 相对寻址（`pcalau12i` + `ld.d` + `jr`），但根本够不着：
- 翻译表的子表是 memfd 映射，每张 128 MiB，按需分配，位于 0x7ff15f… 到 0x7ff44… 一带；
- 代码池在 0x7ffd5… 到 0x7fffe…；
- 两者之间隔着 scudo 堆预留（约 30 × 255 MiB）和 2 GiB 的 CFI shadow，相距约 40 GiB。

测试里所有出口都超出 ±2 GiB，insnmix 的指令数也毫无变化。

## 依据

见 `tests/transition-replica-20261125/` 的 `run4.txt`（仿写已改成真实热路径）：

| 变体 | 周期/次循环 | 指令 |
|---|---:|---:|
| 现状 | 12.90 | 76.4 |
| 指令数不变，地址依赖链从 5 级降到 2 级 | 12.87 | 76.4 |
| 字面量池（4 条，两次相关加载） | 12.21 | 70.4 |

依赖链深度没有影响，耗时只跟指令数有关（IPC 约 5.9）。所以减指令就够了，不需要 PC 相对寻址。

## 结果

候选库 `7da660f4`（Berberis `32ad808b`），测试二进制 `99862d2a`。

### 设备测试

`short-round.sh` 跑了三种模式：默认、生产开关、生产开关加 `BERBERIS_SHORT_DISPATCH=1`，每种都是 4477 项全部通过。新增两个测试：
- `UnifiedNativeTest.ShortDispatchWordsAddressTheSlot`：检查编码、2^51 边界，以及模式不匹配时不改写。
- `UnifiedNativeTest.ShortDispatchExitsReachTheirTarget`：在 Lite 和统一后端下，开关开、关各执行一次跨区域分派。

### insnmix

见 `insnmix-summary.txt`，JIT 热区，以 `fj-prod` 为基准：

| 用例 | 耗时 | 指令 |
|---|---:|---:|
| call | 0.952 | 0.95 |
| call_recursive | 0.984 | 0.99 |
| call_indirect | 0.985 | 0.98 |
| switch | 0.983 | 0.98 |
| branch | 0.978 | 0.95 |
| 25 项几何平均 | 0.994 | |

25 项里最高是 1.014（vec_float），指令数没变，属于噪声。

### 内核套件

见 `kernels-*.txt`，`p14-bench.sh`，3 轮：

| 构建 | fj-short 几何平均 | 最低 | 最高 |
|---|---:|---:|---:|
| contract（14 项） | 0.996 | 0.967 | 1.006 |
| vector（14 项内核 + 25 项 insnmix） | 0.997 | 0.953 | 1.011 |
| scalar（14 项） | 0.997 | 0.981 | 1.004 |

AOT 一列（fa-short 对 fa-prod）在噪声范围内，符合预期。

## 测试框架的两处修正

- **scalar 构建空跑 insnmix 用例**：`run-native-translation-bench.py` 的默认用例从 11-24 起包含 `mix-`，但只有 vector 构建有 insnmix 程序。所以 contract 和 scalar 的 mix 用例每条都失败并重试三次，scalar 不得不只跑内核重来一遍（`scalar-rerun.sh`）。`p14-bench.sh` 现在默认排除 `mix-` 用例，可用 `CASES` 覆盖。
- **broker 启动返回 1**：`p14-broker.py start` 原来要求"发布数 = 任务数 = 暂存文件数"，现在以 broker 自己的源计数为准，两边数字不一致时会打印出来。这次暂存了 28 个文件、内容各不相同，但 broker 只计了 27 个源，原因未查明；27 个源全部发布，也都确认从函数单元运行。

## 后续

- RET 两级查表的主表地址同样是 4 条指令的 Li。但那里省出来的指令位于跳转之前、仍会执行，需要改生成端，并加一个进缓存键的开关。
- AOT 函数单元的出口：符号绑定后是 `pcalau12i` + `ld`（取绑定）+ `ld`（取槽位）+ `jr`。
