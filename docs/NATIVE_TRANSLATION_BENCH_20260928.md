# 开源负载：Android LA64 原生 / ARM64 翻译同机对照

完成：2026-09-28T14:36:45+08:00。

四类开源负载、14 个子项、两种编译模式均已构建并在同一台 3A6000 的
Android/Waydroid 中完成三轮对照。每模式 84 个进程运行 / 252 次内核调用，
两模式共 168 个进程运行 / **504 次调用全部通过结果校验**。
同一模式内 28/28 个子项（两模式合计）的原生/翻译/重复校验输出完全一致；
跨两种模式 14/14 个子项的校验输出也完全一致。这里的校验输出已剔除计时行。

## 稳态测量

以下是允许自动向量化（ARM NEON / LA64 LSX，应用源码编译关闭 LASX）的一组，
单位为每次固定工作量的毫秒数，采用六个预热后样本的中位数。
右列列出同一负载关闭编译器循环/SLP 向量化后的比值。
比值越大，翻译执行相对原生越慢；不是 Geekbench 分数。

| 子项 | LA64 原生 / ms | ARM64 翻译 / ms | 翻译/原生耗时 | 关闭自动向量化后的翻译/原生耗时 |
| --- | ---: | ---: | ---: | ---: |
| SciMark FFT | 177.770 | 2843.211 | 15.99× | 13.69× |
| SciMark SOR | 135.270 | 1408.498 | 10.41× | 9.68× |
| SciMark LU | 48.569 | 1221.351 | 25.15× | 20.55× |
| SciMark 稀疏矩阵 | 111.158 | 2173.177 | 19.55× | 19.54× |
| SciMark Monte Carlo | 19.116 | 197.754 | 10.34× | 7.94× |
| TSVC 普通循环 float | 320.661 | 2553.896 | 7.96× | 15.89× |
| TSVC 普通循环 double | 423.074 | 3438.390 | 8.13× | 14.65× |
| TSVC 归约 float | 574.812 | 5197.265 | 9.04× | 9.90× |
| TSVC 归约 double | 576.241 | 4362.275 | 7.57× | 8.31× |
| TSVC 间接寻址 float | 60.118 | 1200.194 | 19.96× | 20.01× |
| TSVC 间接寻址 double | 64.822 | 1154.121 | 17.80× | 17.78× |
| Bullet 3000 fall | 252.870 | 1583.693 | 6.26× | 5.62× |
| Bullet ragdolls | 150.866 | 1254.836 | 8.32× | 7.69× |
| 7zip LZMA | 133.961 | 557.636 | 4.16× | 4.32× |

LZMA 编码单独耗时比为
4.67×，
解码为 2.52×。

所有子项/架构的六个预热样本中，最大极差/中位数为：
向量组 3.61%，标量组 3.63%。
`first_seconds`、完整 min/max 和每次原始值见各目录 JSON。
首次调用不包含进程启动、ELF 加载和静态构造，因此不等于应用冷启动耗时。

## 向量化敏感性与下一步

正值表示向量化版更慢，负值表示向量化版更快。

| 子项 | 向量化版相对标量版：LA64 耗时变化 | 向量化版相对标量版：ARM64 翻译耗时变化 |
| --- | ---: | ---: |
| SciMark FFT | -8.22% | +7.18% |
| SciMark SOR | -2.27% | +5.18% |
| SciMark LU | -50.20% | -39.07% |
| SciMark 稀疏矩阵 | -0.08% | -0.01% |
| SciMark Monte Carlo | +0.04% | +30.42% |
| TSVC 普通循环 float | -39.80% | -69.82% |
| TSVC 普通循环 double | -23.94% | -57.79% |
| TSVC 归约 float | +0.05% | -8.64% |
| TSVC 归约 double | +0.00% | -8.86% |
| TSVC 间接寻址 float | -0.06% | -0.31% |
| TSVC 间接寻址 double | -0.27% | -0.11% |
| Bullet 3000 fall | +0.89% | +12.39% |
| Bullet ragdolls | +3.40% | +11.84% |
| 7zip LZMA | +3.07% | -0.70% |

- 双精度 LU/FFT 与稀疏、间接寻址负载是优先分析对象。LU 的 ARM 热循环
  包含 `FMUL V.2D`、`FSUB V.2D` 和成对向量加载；稀疏矩阵包含
  标量 double 乘加和间接加载。应继续用这些可复现内核采样生成代码，
  判断浮点保护/状态、寄存器搬运和访存/区域边界的具体份额。
- Monte Carlo 的 ARM 向量化版本耗时增加约 **30.4%**。
  反汇编确认 `Random_nextDouble` 把两个整数状态更新合成
  `ADD V.2S` / `CMEQ` / `BIT`，伴随 SIMD 与通用寄存器之间的数据搬运；
  标量版使用 GPR 运算与 `CSEL`。这提供了短 SIMD 序列的优化样例。
  目前是构建组合的性能差异，尚未隔离代码布局等因素，也没有把差值全部
  归因于某条指令。两种编译模式分批执行，跨模式归因仍应做专项交替 A/B。
- 这些负载尚未接近当前原生实现的效率；比值不能直接换算成可实现的
  JIT 提升倍数、Geekbench 分数或游戏帧率。

## 可复现配置与范围

- 上游 [llvm-test-suite](https://github.com/llvm/llvm-test-suite/tree/4c0824abd6755705b37248be0c83dc614154adbe)
  固定提交 `4c0824abd6755705b37248be0c83dc614154adbe`，源码保持干净。
  算法来自 SciMark2-C、TSVC、Bullet 和 7zip 的 LZMA C 核心；新增固定工作量、
  计时和校验驱动。这是适配后的选定负载，非完整上游跑分或官方综合得分。
- 共 36 个 ELF（每架构/编译模式九个）；同一个 Clang 21 `clang-r563880c`，
  `-O3 -fno-fast-math -ffp-contract=off -fno-builtin`，无 LTO。
  native 为 LA64 Android/bionic，不是 AOSC/glibc，也不是 WSL x86 参考。
  平台 bionic / ARM64 bionic 与编译器后端并不完全相同，耗时比包含这些差异。
- 原生和翻译都固定逻辑 CPU 0，单线程、相同输入/迭代次数。
  三轮执行顺序 LA→ARM、ARM→LA、LA→ARM；每个进程首次调用后再测两次。
  未改变频率策略；未测多核、UI、JNI、GPU 或硬件编解码。
- 计时包含每次内核的初始化、校验、释放和打印；FFT 还验证逆变换误差，
  LZMA 每轮检查返回状态、输入消耗长度、输出长度和逐字节解压结果。
  不是只测汇编指令本身，也不代替完整浮点异常/JIT 正确性套件。
- 使用当前已部署的库 `7f81c317c9dd10b93885b3c19d69a5290889f69081be194863034210cc9e0e06`；
  boot ID `4e694abe-6228-48c6-a690-9b0c80a2add3`。前后均校验库/启动身份。
- 仅对 benchmark 环境设置 `BERBERIS_CODE_CACHE=0`、profiling/monitor=0，
  保持普通内存 JIT；避免持久缓存读写干扰，测试结束无需恢复全局设置。
  本机 64 MiB / ahead=1 / monitor=0 等 Berberis 属性前后完全一致。
  本轮未开启回退监控，没有据此作出全应用缺口为零的结论。

## 文件与使用

- [构建与测试说明](../tests/native-translation-bench/README.md)
- [构建脚本](../scripts/build-native-translation-bench.py)
- [同机对照脚本](../scripts/run-native-translation-bench.py)
- 输出校验器四项测试通过：完整记录、截断/异常退出/乱序/无效计时、错误校验和/非有限值、浮点容差。
- 证据：工作区 `logs/native-translation-bench-20260928/`。
  `vector/` 与 `scalar/` 包含全部 stdout/stderr/命令、元数据、哈希、结果和汇总；
  `codegen/` 包含 LA64/ARM64 反汇编，`source-snapshot/` 固定本轮驱动/脚本。
  `comparison.json` 同时汇总两种模式。`smoke/` 是先行验证，工作量与正式轮不同，不混入正式统计。
- 构建目录 `benchmark-workspace/build-{vector,scalar}/` 保留二进制、编译日志、
  `build.json`、CMake 工具链和 `compile_commands.json`。
- 测试部署目录：向量组 `/data/local/tmp/native-translation-bench-1790576484445605595`；
  标量组 `/data/local/tmp/native-translation-bench-1790576852912198321`。
  本轮没有更新系统库或镜像，没有清理应用数据/缓存/已有备份。
