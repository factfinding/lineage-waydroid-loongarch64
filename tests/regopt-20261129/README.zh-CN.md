# 在函数级 AOT 单元上重新测 region_optimization（2026-11-29）

- 开关 `berberis.region_optimization` 早就有，默认关闭，进 codegen key。它做三件事：已知位折叠（包括 MOVZ+MOVK 拼常量）、公共子表达式消除、删除死节点。
- 2026-11-09 在小 JIT 区域上测过，有回退，所以一直关着（`docs/BERBERIS_SECOND_TIER_PLAN_20261118.zh-CN.md` 1.6 节）。
- 来由：`../libm-20261129/` 的发现 4。
- 修复：Berberis `ed4a4453`，候选库 `75ed9e01`，测试程序 `4f019d55`。

## 第一次测量（`before/`，部署的库 `1482a718`，没改代码）

| 测试组 | JIT（相对 fj-prod） | AOT（fa-regopt 相对 fa-prod） |
|---|---:|---:|
| contract | 0.979 | 0.990 |
| vector | 0.968 | 0.995 |
| scalar | 0.976 | 0.993 |

- JIT 下已经没有当初的回退了。
- AOT 产物大小几乎没变（91,904,112 → 91,902,696 字节），说明优化器没有作用到函数级单元上。

## 原因和修复

- `OptimizeRegion` 的 `Analyze` 和 `Compact` 都只把块 0 当作可达的起点。
- 函数级单元的其他入口块因此不可达，被 `Compact` 删掉，验证失败。优化是事务式的，于是整体回退，单元保持原样。
- 修复：所有入口块都算可达，它们的参数仍然是未知值。
- 函数级单元可能比热区域大一百倍，而且是离线编译，所以给更大的预算：访问次数 5000 万（原来 20 万），值的个数 4,194,304（原来 65,536）。
- 新测试 `UnifiedIRTest.OptimizationKeepsEveryEntry`：两个入口的区域，只有第二个入口能到达的块里有可折叠的常量和公共子表达式。优化前后两个入口的结果和 IR 参考解释器一致。

## 修复后（`r1/`，各 3 轮）

**正确性**
- 定向测试 290 项（UnifiedIRTest、全部 UnifiedNativeTest 和 MappedAotTest），开和不开优化都全过。
- 完整设备套件 4507 项：默认、生产开关、生产开关加 region_optimization，三种模式都全过。

**性能**

| 测试组 | JIT | AOT（修复前） |
|---|---:|---:|
| contract | 0.977 | **0.975**（0.990） |
| vector | 0.971 | **0.977**（0.995） |
| scalar | 0.984 | **0.985**（0.993） |
| insnmix | 0.997 | 0.994 |

- 变快最多的用例：

  | 用例 | 比 |
  |---|---:|
  | fft | 0.89–0.93 |
  | lu（contract、vector 组） | 0.91–0.95 |
  | lzma（AOT） | 0.85–0.88（生产 AOT 0.89–0.91） |
  | Reductions（AOT） | 0.93–0.95 |
  | insnmix bitfield | 0.835 |

- AOT 产物 91,904,112 → 91,813,040 字节（−0.1%）。

**回退：是循环位置造成的（`align/`，各 5 轮）**
- insnmix 的 load_pair 在 JIT 和 AOT 下都是 1.10，load_indexed 的 JIT 是 1.05。
- 打开 `berberis.loop_alignment`（循环头 16 字节对齐）后：

  | 用例 | 生产 | region_optimization |
  |---|---:|---:|
  | load_pair | 0.886 | 0.888 |
  | load_indexed | 1.182 | 1.188 |

- 也就是说，差别来自循环头落在哪里，和优化器生成的代码无关。
- 循环对齐本身对不同用例影响相反，以后单独看。
- 另外几项约 3% 的变化（scalar 组 lu 和 sparse，contract 组 IndirectAddressing-dbl 的 AOT）在噪声和布局影响的范围内，方向也不一致。

## 文件

- `regopt-round.sh`：第一次测量（不改代码）。
- `regopt-fix-round.sh`：修复后的一轮。依次是定向测试（两种环境）、三种模式的完整套件、kernels 和 insnmix。
- `before/`：第一次测量的 kernels 汇总。
- `r1/`：修复后的一轮。
- `align/`：循环对齐对照。

## 后续

- 部署时持久化 `berberis.region_optimization=1`。部署与否由用户决定。
- 循环头的位置能让同一个循环差 10–18%。一律对齐不划算（loop_alignment 已经测过，是关闭的），需要更细的规则。
