# PC 相对地址在翻译时算出（berberis.pc_relative_addresses，2026-11-29）

新开关 `berberis.pc_relative_addresses`，默认关闭，进 codegen key。
- 实现：Berberis `815b4a2a`。
- 候选库 `9da3bd5a`，测试程序 `b2f825fe`。
- 来由：`../libm-20261129/` 的发现 3（`__kernel_cos` 里每个 `adrp` + `ldr` 常量加载要 10 条指令）。

## 背景

统一后端里，`$s7` 在区域主体中始终等于区域起点的 guest pc。原来的翻译：
- `adrp`：在运行时从 `$s7` 重新算页地址：`addi.d`、`srli.d 12`、`slli.d 12`，再加页偏移，共 5 条左右。
- `ldr [xN, #imm]`：先把偏移加进地址（`addi.d`，或 `ori` 加 `add.d`），再 sanitize（`bstrpick.d 55,0`），最后用偏移 0 访问。
- 所以一对 `adrp` + `ldr` 约 10 条。`LDR (literal)` 的翻译方式相同。

## 做法

**IR 折叠（`opt::FoldPcRelativeAddresses`）**
- 64 位的"`kPcAddress` 值加或减常量"，改写成一个新的 `kPcAddress` 节点：沿用原基址的 pc 和 shift，立即数相加。
- 于是 `adrp` + `add`，以及 `adrp` + `ldr`/`str`/`ldp`/`stp [xN, #imm]` 和 `LDR (literal)` 的地址，都成了 `kPcAddress` 值。
- 每个值都不变：IR 参考解释器在折叠前后得到相同的状态和内存（`FoldPcRelativeAddressesKeepsEveryValue`）。

**发射**
- `kPcAddress` 值等于 `$s7` 加一个翻译时已知的常量，`adrp` 的页地址也在翻译时算出。
- 地址是这类值的访存（`opt::PcRelativeAccess`）：
  - 基址用 `$s7`，或本块里另一个仍在寄存器中的 `kPcAddress` 值，偏移直接放进访存指令。
  - 离基址近时 1 条，加一次 `addi.d` 时 2 条，远时 `lu12i.w` + `add.d` + 访存共 3 条。
  - Q 寄存器的 `vstelm.d` 有单独的偏移范围，同样处理。
- 不做 sanitize：guest pc 加上 `adrp` 或字面量的偏移，不可能带标签；只有结果小于零时，它才和 sanitize 后的地址不同，而两者都会故障。
- 寄存器分配器（`NativeAllocationOptions::pc_relative_addresses`）不把这类访存的地址算作使用。只被访存使用的地址既不占寄存器，也不生成代码。

**前提：代码只在翻译时的页内偏移上运行**
- `adrp` 的页地址在翻译时算出，所以生成的代码只能在 `pc & 4095` 与翻译时相同的地址上运行。
- 现有的复用路径都满足这一点：
  - AOT 装载器本来就检查页内偏移（`loader.cc` 的 "page offset"）。
  - 持久 JIT 缓存按文件偏移匹配记录，映射按页对齐，alias 命中也一样（`persistent_code_cache.cc`）。
  - 进程内 JIT 的代码只在翻译它的地址上运行。
- `UnifiedNativeTest.UnaryBitOperationsAndPcAddresses` 原来把同一份代码放到另一个页内偏移去运行。开了这个开关后，改成放到另一页的相同偏移处（r1 里这一项失败，r2 修好）。

## 结果

**正确性（`r1/`、`r2/`）**
- 定向测试 73 项，不设和设 `BERBERIS_TEST_PC_RELATIVE_ADDRESSES=1` 两种环境下都全过。其中包括新测试、字面量和成对访存、故障恢复、持久缓存和 AOT 单元的重定位。
- 完整设备套件 4505 项：
  - 默认和生产开关两种模式下，r1 全过。
  - 生产开关加本开关的模式下，r1 只有上面那一项失败，r2 修好后全过。
- 新测试：
  - `PcRelativeAddressesMatchInterpreter`：5 段程序，代码放在 3 种页内偏移，开和关两种情况都和解释器对比，并要求代码变小。
  - `PcRelativeAddressesRecover`：比较桩恢复和表恢复。
  - `FoldPcRelativeAddressesKeepsEveryValue`：IR 参考解释器。
  - `PersistentCodeCacheTest.PcRelativeAddressesRebindToTheLoadingMapping`：记录装到同一文件的第二个映射上。

**代码量**
- 测试程序从 524–5120 字节减少 4–16%（`r2/sizes.txt`）：
  - 整数加载程序 836 → 716；
  - 字面量程序 536 → 452；
  - 浮点和 Q 程序 5120 → 4936。
- 基准源的 AOT 产物 92,304,992 → 91,904,112 字节（−0.43%）。

**性能（`r1/`，各 3 轮）**

kernels 几何平均：JIT 一栏相对 fj-prod；AOT 一栏是 fa-pcrel 相对 fa-prod 之比。

| 测试组 | JIT | AOT |
|---|---:|---:|
| contract | 0.994 | 0.997 |
| scalar | 0.997 | 1.001 |
| vector | 0.994 | 0.998 |
| insnmix | 0.998 | 1.002 |

- kernels 的热循环里几乎没有这类访存，所以基本持平，单项都在 ±2% 的噪声内。
- insnmix 里：libc_memcpy（每次调用都经过 PLT 桩 `adrp` + `ldr` + `add` + `br`）JIT 0.953，libm 0.986，其余持平。
- 收益应该主要在调用多、全局变量访问多的真实应用代码里：PLT 桩、GOT 访问，以及 il2cpp 方法开头的初始化检查。这些 kernels 测不出来。

## 文件

- `pcrel-round.sh`：一轮测试。依次是定向测试（两种环境，失败就停止）、三种模式的完整套件、kernels 和 insnmix（prod 对 pcrel）。
- `wait-idle.sh`：等设备连续空闲后再开始一轮。
- `r1/`：完整一轮。
- `r2/`：修好测试后的定向测试和 pcrel 模式套件。

## 后续

- 2026-11-29 17:03 与 `berberis.native_ties_away` 一起部署（库 `1482a718`），`berberis.pc_relative_addresses=1` 已持久化，部署后 insnmix libc_memcpy 0.978，见 `../deploy-20261129d/`。
- 只在快照和出口里需要的 `adrp` 值（比如 GOT 加载 `adrp x8; ldr x8, [x8, #off]` 里的 x8），现在仍然算进寄存器。
  - 可以把它们改成恢复表里"`$s7` 加常量"的位置。
  - 但远地址无论如何都要 `lu12i.w` + `add.d`，这样只省一个寄存器，不省指令，暂不做。
