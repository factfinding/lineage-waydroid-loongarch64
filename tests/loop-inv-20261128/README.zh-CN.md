# 循环不变量合并与冷 home 值（2026-11-28，未提交）

两个分配器原型，叠加在生产开关（含 `trivial_parameters`）之上测量。结论是有好有坏，按「无效或回退就关闭」不提交。代码在 `invariant-cold.diff`。

- `invariant_parameters`：Braun 等人的平凡 φ 判定。若一个块参数的所有入边传来的值都是同一个值，或者就是它自己（包括经过其他这样的参数），它就是那个值的副本；它和这个值的复制跳过 Briggs/George 保守测试。循环头上的循环不变量就是这种情况。
- `cold_home_values`：要求 `home_values` 打开。一串转发参数如果全部等于本槽的 home，经过循环，而且只在循环外（估计频率 1）用于计算或根本不用，就整串留在 home。函数单元里的 LR 就是例子。

## 分配模型

`alloc-model.txt` 来自 `register_allocation_loongarch64_test.cc` 的 `PrototypeLoopInvariants`（只在原型里有）。用全部生产开关；total 是加权边复制加块内溢出访问。

| 区域 | prod | inv | cold | 两者 |
|---|---:|---:|---:|---:|
| lu | 1659 | 992 | 478 | 479 |
| fft | 1465 | 1889 | 1036 | 1036 |
| sor | 390 | 390 | 395 | 395 |
| sparse 单元（contract） | 767 | 748 | 1338 | 1020 |
| sparse JIT 区域（contract） | 1167 | 799 | 1064 | 1008 |
| sparse 单元（vector/scalar） | 3164 | 1324 | 1466 | 1020 |
| sparse JIT 区域（vector/scalar） | 1135 | 799 | 1064 | 1008 |
| lzma skip 单元 | 33393 | 17872 | 33393 | 17872 |

vector/scalar 构建的 `SparseCompRow_matmult` 用 `fmul`+`fadd` 代替 `fmadd`。在模型里，它的单元比 JIT 区域贵 2.8 倍，复现了实测的 AOT 慢 12%；contract 构建则相反，也和实测一致。

## 实测

库 `7b6f8175`。设备测试 5 种模式（default、production、inv、cold、both）各 4479 项全过（`suites.txt`）。内核见 `kernels-*.txt`（相对 fj-prod），insnmix 见 `insnmix-vector.txt`。

| | contract | vector | scalar |
|---|---:|---:|---:|
| fa-prod | 0.991 | 1.000 | 1.008 |
| fa-inv | 0.989 | 0.991 | 1.003 |
| fa-cold | 0.994 | 0.994 | 1.003 |
| fa-both | 0.990 | 0.994 | 1.003 |
| fj-inv | 0.996 | 1.001 | 1.003 |
| fj-cold | 0.995 | 1.000 | 1.000 |
| fj-both | 0.994 | 1.000 | 1.001 |

- 好的：
  - lzma 的 AOT：inv 快约 3%（0.950 到 0.920）；
  - vector/scalar 的 sparse AOT：1.13 降到约 1.03，基本补上了和 JIT 的差距；
  - lu 的 JIT：cold 快约 5%。
- 坏的：
  - vector/scalar 的 sparse JIT：慢 3–5%；
  - scalar 的 bullet AOT：inv 慢约 2%；
  - insnmix 的 bitfield：cold 慢 12.7%；
  - insnmix 的 fp_compare：cold 慢 5%。
  - insnmix 这几项指令数完全不变（i1.00）。
- 分配模型对 JIT 区域的预测不准：模型里 sparse JIT 区域变好，实测变差。

## 文件

- `loop-inv-round.sh`：设备测试、内核和 insnmix 一轮，需要打上 `invariant-cold.diff`。
- `p14-overhead.py`：把 p14-prof.py 的整次剖析样本按宿主指令类别归类（标志位、nop 槽、地址清洗、FP 高半清零、FPCR 检查、信号检查、复制、栈和状态访问等），后续轮次都用它。
