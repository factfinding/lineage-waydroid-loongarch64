# AOT 入口发现与无入口任务（2026-11-15）

接着 `tests/aot-retry-20261115/` 第 7 节做。原始数据在工作区 `logs/aot-roots-20261115/`。

## 1. 起因

18:15 部署 `87859519` 后，有 3 个系统任务以 `no supported ELF entry points` 失败：

- 皇室战争的 `libapp.so`：Flutter/Dart AOT 快照，只导出数据符号；
- YouTube 的两个 18 KB 小库：不导出任何函数。

当时编译器只从 `e_entry` 和节头表里的符号表找起点。这类失败和其他失败一样按退避重试，而编译进程的报错写到 stderr，被 init 丢掉了。

## 2. 修改（Berberis `b7ac0b1b`，没有开关）

1. **从动态段找起点**：
   - 起点来源：
     - DT_INIT 和 DT_FINI；
     - preinit/init/fini 数组：既读数组里直接写着的地址（RELR 方式），也读指向数组的 R_AARCH64_RELATIVE 重定位里的加数；
     - 通过 DT_HASH 或 DT_GNU_HASH 找到的导出函数。
   - 效果：没有节头表的库也能找到起点，YouTube 的两个小库因此可以编译。
   - broker 用地址 0 表示"没有入口"，现在不再把它当作起点：在第一个段可执行的库里，地址 0 是 ELF 头。
2. **"没有入口"单独标记**：
   - 编译器找不到任何能编出代码的起点时，设置 `AotBuildStats::no_entry_points`，编译进程以退出码 3 结束。
   - 不带入口的任务得到这个结果后，broker 记为 `no-entry-points`，同一个 key 不再重试。
   - 运行时查询会带着正在翻译的地址，这样的任务立即排队，作为新任务处理；如果它也找不到起点，就按普通失败退避。
   - 发布成功后总是删除 `.fail` 记录。
3. **报错写进 logcat**：编译进程失败时，把报错连同源路径、范围和入口写进 logcat：`berberis-aot: worker failed on ...`。
4. `.fail` 的格式、解析和重试规则移到 `background.h`，作为可以单独测试的函数。

## 3. 验证

- 设备上运行 `--gtest_filter='*Aot*'`：78 项通过（新增 4 项），2 项跳过，和以前一样（`test-aot2.log`）。
- 新增测试覆盖：
  - 没有节头表、`e_entry` 为 0 的 ELF，分别用 DT_HASH 和 DT_GNU_HASH 时，都能从动态段找到 3 个起点；
  - 去掉动态段后报告"没有入口"；给出明确入口后仍能编译；
  - `.fail` 记录格式的往返和对畸形内容的拒绝；
  - 重试规则。
- 在设备上用候选库（通过 `LD_LIBRARY_PATH`）按 broker 的参数重跑（`aot-diag2.log`）：

| 库 | 旧库 | 候选库 |
|---|---|---|
| 皇室战争 `libapp.so` | exit 1 | **exit 3**，logcat 有报错和源路径 |
| YouTube `librenderer_gl_android.so` | exit 1 | **成功**，产物 9440 字节 |
| YouTube `librenderer_gl_android_v1.so` | exit 1 | **成功**，产物 9440 字节 |
| YouTube `librive-android.so`（对照） | 成功，11936 字节 | 成功，17640 字节（多了初始化和退出函数） |

候选库 `1f591d7f…`，测试程序 `5cdcd3eb…`。**未部署**。部署后系统 AOT 会再次从零重建。
