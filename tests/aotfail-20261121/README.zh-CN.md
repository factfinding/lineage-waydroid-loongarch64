# 部署后的两个 AOT 失败和原神计数问题（2026-11-21）

15:55 部署库 `dadb8988` 后，系统 AOT 开始按 v2 重建，翻译缓存页面上出现了三个问题：

- 原神和 B 站各有一个库编译失败；
- 原神的计数对不上，显示 35/37，外加 1 个失败。

修复的 Berberis 提交：

- `4e366e86`：运行时操作离单元起点太远；
- `8acb3807`：`PreserveRegister` 平方级开销；
- `a0bbe057`：状态里新增 `profile_waiting`。

waydroid-desktop 的修复是 `da095a6`，版本 0.6.1。17:09 随库 `5d66eb0e`（含退出时销毁锁的修复 `93cafb5e`）和 waydroid-desktop 0.6.1 一起部署，见 `../deploy-20261121b/`。

## 1. 原神 `libthemis.so`：worker 因 signal 6 退出

`libthemis-abort.txt` 是 crash 缓冲区里的 tombstone 摘录：

```
Abort message: 'frameworks/libs/binary_translation/assembler/include/berberis/assembler/loongarch64.h:1563: CHECK failed: 2620 <= 2047'
#04 Assembler::AddiD   #05 Emitter::Run   ...   #08 aot::CompileFunctionUnits
```

- **原因**：块如果以运行时操作结尾（SVC、CNTVCT、IC IVAU），生成代码会用 `addi.d` 把这条指令相对单元起点的偏移加到 `$s7` 上，以此给出它的客户 PC。
  - 一档区域和热升级区域都很小，偏移远小于 12 位立即数的上限。
  - 函数级单元可以很大。`libthemis.so` 是安全类库，在函数中段直接用 SVC，偏移达到了 2620 字节。
  - CHECK 失败会让整个 worker 退出，所以整个库都没有产物，而不只是丢一个单元。
- **修法**：偏移超出立即数范围时先装进 `$t0`，和额外入口的入口桩一样处理。
- **验证**：
  - 新测试 `UnifiedNativeTest.FunctionUnitRuntimeOperationFarFromStart`：单元起点后 2800 字节处放一条 CNTVCT，检查 PC 是否准确。修复前这个用例会 abort。
  - `libthemis.so` 的 v2 产物能完整编出来了：272 个单元，4.1 秒。见 `verify.txt`。

## 2. B 站 `libijkffext.so`：超出 CPU 预算

- **现象**：可执行段 4.07 MiB，按公式预算是 300 秒（最低值）。
  - 单线程、空闲时，v2 编译要 **237 CPU 秒**，见 `aotfail-bench.txt`；
  - broker 里 4 个 worker 并发，CPU 时间被拉长，超过了 300 秒。
- **定位**：用 `eh_functions.py` 导出 `.eh_frame_hdr` 里的函数，按大小分组单独编译，见 `ijk-units.txt`。
  - 有 CFI 的 3405 个函数加起来只要约 18 秒。
  - 其中最大的一个在 128 KiB 的上限：它是从最后一个表项一直延伸下去的手写 NEON 汇编，没有 CFI。这一个单元就要 14.2 秒，其中发射阶段 10.3 秒。
  - 完整产物另外还编了约 0.9 MB 这类没有 CFI 的汇编，切成了多个接近上限的大单元。
- **根因**（perf，见 `ijk-perf.txt`）：
  - 70% 的时间花在 `EmitColdPaths` 里内联的 `PreserveRegister` 上。
  - 每个浮点慢路径会调用它 15 次，每次都把整个单元的所有值扫一遍。
  - 总代价是"站点数 × 值的个数"，随单元大小平方增长。
- **修法**：首次查询时，为每个块的每个（类型，寄存器）建立一张表：按定义位置排序，记录 last_use 的前缀最大值。之后每次查询只做一次二分，结果和原来完全相同。
- **验证**（`verify.txt`）：生成的代码逐位相同，三组单元哈希都没变。

  | 编译项 | 修复前 | 修复后 |
  |---|---|---|
  | 最大单元 | 14.2 s | 4.7 s（发射 10.3 → 0.76 s） |
  | 完整产物 | 237 s | **57 s** |

  所以这次失败的根本原因是编译太慢，预算公式不用改。
- **还剩下的**：
  - 原子操作和独占存储每次都会复制一份完整的 `plan_.locations`，在原子操作很多的大单元里仍然是平方级的；这次的库里不明显。
  - 没有 CFI 的大段汇编被切成接近上限的大单元，分配阶段仍然要 3.8 秒。

## 3. 原神计数：35/37，加 1 个失败

- **原因**：`libyuanshen.so` 的可执行段有 318 MiB，开启 `berberis.aot_profile_units` 后，它要等 profile 收集到 1024 个偏移才会进入队列。
  - 在那之前，它不属于已发布、排队、失败、无入口中的任何一种；
  - 但它计入了 `jobs`，所以总数凑不齐。
- **修法**：
  - `ctl status` 为每个包新增 `profile_waiting`，统计"没有产物、没有排队、也没有失败、正在等 profile"的大范围；
  - waydroid-desktop 0.6.1 在缓存页面显示"等待 profile N"，鼠标悬停时显示已收集的偏移数。
- 部署后的状态见 `status-after-deploy.json`。
- **waydroid-desktop 测试**：Python 78 个、Node 5 个都通过。Electron 界面冒烟测试需要显示服务器，构建机上没有，要在设备上验证。

## 测试

- 相关套件 249 个用例通过：`*FunctionUnit*`、`UnifiedNative*`、`MappedAot*`、`AotProfile*`、`AotBackground*`。
- 全量设备测试：4454 个通过，24 个跳过（基准测试和需要手动开启的用例），见 `device-suite.log`。
