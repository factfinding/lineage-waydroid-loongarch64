# 安兔兔 UX 现场采样（2026-09-25 16:15–16:19 CST）

结论：本次 UI 卡顿主要耗在 ART 的 Java/Dex 执行路径。20 秒主线程用户态 CPU
采样的 98.31% 位于 libart.so，主线程约占满一个核。ConstraintLayout 求解、列表
滚动时的测量/绑定，以及文字 Emoji 处理均出现在实际 Java 栈中。

## 现场与采样范围

- 前台 `com.antutu.ABenchMark/com.android.module.benchmark.platform.ux.ActivityUILagTest`。
- Android PID/TID 7408，宿主 PID/TID 108522；容器 99855。
- 首轮全进程 perf：25 秒，99 Hz，cpu-clock:u，8 KiB DWARF 栈，同时保存逐线程
  `/proc` 状态和 gfxinfo。该窗口包含主动 SIGQUIT 的开销，不能直接代表无采集时性能。
- 16:16:08 主动发送一次 SIGQUIT，应用自带 ucrash 转发给 ART；16:16:22 完成
  `trace_10`。转储约 14 秒，期间有 GC suspend 延迟。没有再次主动发送 SIGQUIT。
- 转储结束后，独立采集主线程 20 秒，同样 99 Hz 用户态 cpu-clock，1,947 样本，
  lost=0，估算用户态 CPU 时间 19.667 秒。下述 CPU 占比均来自这一轮。
- 下载了系统此前自然产生的 16:07、16:11、16:15 ANR，避免把主动转储当成唯一证据。
- 16:19:09 复查仍在同一 UX Activity，应用 7408、zygote 207、system_server 455
  均存活；回退监控仍为 1。未修改属性、部署代码、清理数据或重启应用。

## CPU 与堆栈证据

主线程用户态样本分布：libart.so **98.31%**，libc.so 1.44%，libhwui.so 0.15%，
其余两个库各 0.05%；此采样没有 Berberis 或 guest native DSO 样本。
该分布是这一时段、这一线程的 CPU 样本，不代表整场跑分或 GPU 利用率。

| 热点 | 主线程样本占比 |
| --- | ---: |
| `Jit::PrepareForOsr` / `Jit::MaybeDoOnStackReplacement` 的已解析主要桶合计 | 33.75% |
| `RuntimeCallbacks::HaveLocalsChanged` | 13.20% |
| `Thread::ObserveAsyncException` | 3.60% |
| `interpreter::DoCall<false>` | 2.62% |

OSR 数字只合计 report 中显示且明确归属的热点桶，不是全调用树累计，也不能直接
换算成优化收益。匿名 perf 地址是文件偏移；libart RX 段 `p_vaddr-p_offset=0x10000`，
换算后用匹配 build ID `812aced159a24ee835701036acddd262` 的 unstripped libart 解析。
直接将这些 perf 文件偏移交给 addr2line 会得到错误源码位置。

三份自然 ANR 的主线程均 Runnable，Java 栈反复落在：

- `RecyclerView$ViewFlinger.run → LinearLayoutManager.fill/layoutChunk → measure`。
- `ConstraintLayout.onMeasure → ConstraintWidgetContainer.layout → LinearSystem`
  或 `Direct.horizontalSolvingPass`。

主动采集时的 Java 栈落在同一滚动路径中的 `ViewHolder.bindViewHolder → TextView.setText
→ EmojiInputFilter → EmojiProcessor → Character.codePointAt → String.charAt`。

## ART JIT 未产出代码，却重复执行编译相关工作

进程 dump 显示 JIT code cache used=0 KB、entries=0，baseline/fast/optimized/OSR
成功编译计数均为 0。`dalvik.vm.usejit=true`。累计 JIT timing iterations 为
145,352,032，ProfileSaver hot spikes 为 2,832,678；这是进程累计统计，不能当成
20 秒窗口新增量或成功编译数量。

源码 `art/compiler/optimizing/optimizing_compiler.cc:440` 的
`IsInstructionSetSupported()` 没有 LoongArch64；`code_generator.cc:898` 的创建路径
也没有该后端。零 JIT 产出与源码一致。大量时间花在无可用编译代码的 OSR 探测上，
是明确的优化方向。这里是 ART Java/Dex 编译器的问题，Berberis 的 ARM64 指令覆盖
不是这一段主线程样本中的热点。

后续可先阻止不支持后端上的无效 OSR/编译重试，并审查解释器的逐指令检查成本；
更长期的性能改善需要 ART LoongArch64 编译后端。当前没有修改这些行为，也没有
承诺具体加速比例。

## 帧耗时与采集限制

主动 SIGQUIT 之前的 16:15:52.531 HWUI 记录：总 duration=76,865 ms，其中
AnimationStart→PerformTraversalsStart **35,227.6 ms**，SyncStart→FrameCompleted
**17.39 ms**。总 duration 含迟到 vsync/排队，不能说 GPU 绘制一帧花了 76 秒。
这支持主线程列表动画/布局路径是重点；单凭该帧也不能评估整个 GPU 渲染管线。

另外，真实应用经过 ART generic JNI trampoline 的 native 栈出现同一 PC
`0x150124` 重复到 512 帧上限。Java 栈可用且没有递归 abort，但 native 回溯还存在
截断/重复帧问题，并增加转储成本；后续应单独修复，不应把本次完整转储称为低开销。
已有数分钟前的自然 ANR 证明长期 UX 卡顿并非这次主动采样才出现。

原始证据：`logs/antutu-ux-sampling-20260925-1615/`。包含两次 perf.data、report、
逐线程采样、gfxinfo、原始日志、自然 ANR/主动 trace 压缩归档、提取的主线程栈、
`main-symbols.json`、`frames.json` 和最后的进程状态。所有采样进程已结束。
