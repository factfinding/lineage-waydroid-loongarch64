# Geekbench 7 逐细项 perf 剖析（2026-11-16）

## 环境

- **库**：`44d466ef`（Berberis `48014f5f`），19 个持久开关。
- **hwcomposer**：`6a1a35dd`。
- **App**：Geekbench 7.1.0 build 703456，完整 CPU 测试一轮，iterations=5，workload_gap=5000。
- **本轮成绩**：单核 106、多核 401（history.db 第 18 条），与不采样时一致。

## 采集方法

- **采样**：`perf record -F 999 -T -p <宿主 PID>`，覆盖整轮测试（21:06–22:02），共 6,227,741 个样本。
- **perf map**：运行期间临时设置 `berberis.profiling=com.primatelabs.parkdale`，结束后已清除。
- **样本归类**：`gb-extract.py` 在设备上把每个样本分成以下几类：
  - AOT：按产物 unit 表反查客户机地址；
  - JIT：按 perf map 归属；
  - Berberis 运行时：按文件偏移，之后用未剥离的库解析符号；
  - 内核；
  - 其他库。
- **按细项切分**：`gb-report.py` 按 5 秒间隔切分，24 段与结果 JSON 一一对应，时长误差在几秒以内。单核细项还单独统计了工作线程。
- **未进 perf map 的代码**：Berberis 代码池里有部分代码没有写进 perf map，样本显示为 `/memfd:exec`。这部分用 `memfd3.py` 统计，再用 `dump-host.py` 从进程内存取出代码反汇编。

## 主要发现（单核，只看工作线程）

- **Video Player 的 FZ 慢路径**：32.5% 的时间在共享精确浮点叶函数里。
  - Geekbench 把 FPCR 设成只开 FZ。
  - 热区是一个 SGEMM 微内核，在 `gb:0x1d600d0`，128 条指令里有 68 条按元素的 `fmla .4s`。
  - FZ 模式下每条 fmla 都先进入冷路径的输入检查，检查不通过就调精确叶函数，叶函数逐通道用标量 `fmadd.s` 计算。反汇编样本见 `fz-leaf-sample.s`。
  - Game Physics 也有 6.2% 在这类叶函数里。
- **Clang 的翻译开销**：工作线程只有 48% 在执行生成代码。
  - Berberis 运行时占 22%：`opt::AllocateNative` 4.0%，`opt::Verify` 约 4.5%，`RuntimeImageIdentity` 1.9%，等等。
  - libc 占 7.4%，libcrypto 占 1.2%。
  - `RuntimeImageIdentity` 和 libcrypto 来自 AOT 查找（`aot/runtime.cc`）：每次翻译未命中都要打开源文件，调两次 `FileKey`，每次都重新做 `dl_iterate_phdr` 和 SHA-256。
- **Audio Encoder 留在 AOT 代码里**：工作线程 85% 的时间在执行 AOT 代码。Text Processing 有 39%、File Compression 有 16% 在 AOT 代码里。AOT 代码热了以后没有升级成 JIT 统一后端的代码。
- **宿主调用**：Navigation、Ray Tracer、Video Player 有 3% 到 5% 花在宿主调用的进出上（`WrappedHostCall`、`RunHostCallFromGuest`、`GetDispatchAddress`、setjmp）。

## 局限

- 共享 FP 叶函数、函数包装等直接装进代码池的代码没有写进 perf map。
- 本次没有统计 FZ 输入检查的失败率，也没有统计具体是哪类数据触发失败。
- 百分比是采样的周期占比，不是指令数。
