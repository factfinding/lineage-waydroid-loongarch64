# 安兔兔 UX 卡顿与 ANR 转储崩溃诊断

日期：2026-09-25。部署库未改变，build ID `10f5ced967cfe2984b2cc207b1149029`。
本轮检查 core、本地源码、匹配 APK 和已保存日志；没有向活进程发送 SIGQUIT、启动跑分、重启、清理或部署。

## 已确认：采集堆栈会触发原生架构适配缺口

14:35:08 system_server 的宿主 core 给出了完整 41 帧调用链：

```
art::SignalCatcher::HandleSigQuit
art::Runtime::DumpForSigQuit
art::ThreadList::DumpForSigQuit
art::Thread::DumpStack
art::DumpNativeStack
unwindstack::AndroidUnwinder::Unwind
unwindstack::AndroidLocalUnwinder::InternalInitialize
unwindstack::Regs::CurrentArch
abort
  debuggerd_signal_handler
  engrave_tombstone_ucontext
  unwindstack::Regs::CurrentArch
  abort
    crash_handler → recursive-signal protection → SIGABRT
```

`system/unwinding/libunwindstack/Regs.cpp` 的 CurrentArch() 没有 `__loongarch__` 分支，落入 abort()。
CreateFromLocal() 同样缺失；ArchEnum 没有 LoongArch，缺少专用 Regs、ucontext/ptrace 寄存器导入、
ELF 架构识别和信号帧展开。现有 RegsGetLocal.h 的少量汇编不是完整架构支持。
不能只把 CurrentArch 返回值改为别的架构或删除 abort；那会错误解释寄存器和栈。

core 的 linker/libc/libart/libunwindstack 符号 build ID 均与设备一致：

| 文件 | Build ID |
| --- | --- |
| linker64 | 02199c116e257e6b04ea02579db57e35 |
| libc | 52f0e9576df7537fb4b907c0c335eb27 |
| libart | 3d88410d38ecfbf21c0657a8e4cb9b4e |
| libunwindstack | ad1f4a880df8f05c19e5e90e33e734d4 |

这确认了 system_server 因 ANR 诊断动作而崩溃，不是 watchdog 杀进程或本轮 Berberis 跳转越界。
安兔兔 14:34:18 的日志显示相同的 SIGQUIT→Signal Catcher→递归 abort 序列；
没有它的完整 core，故相同深层调用链仍是基于系统缺口和时序的强推断。
这是此前已记录但未修复的独立 native unwind 缺口，这次 core 再次直接验证。

## UX 卡顿位置：绘制提交前的主线程阶段

仅使用原 PID 4652 的 HWUI 日志；新 PID 6787 的 gfxinfo 不代表原测试。

| 日志时间 | 整帧 ms | AnimationStart 到 PerformTraversalsStart ms | traversal 到提交 ms | RenderThread sync 到完成 ms |
| --- | ---: | ---: | ---: | ---: |
| 14:33:27.255 | 780 | 421.843 | 16.757 | 7.529 |
| 14:33:27.705 | 886 | 419.432 | 31.208 | 7.498 |
| 14:33:28.472 | 1217 | 677.115 | 40.390 | 7.774 |
| 14:33:29.688 | 1925 | 1154.574 | 39.040 | 6.058 |
| 14:33:32.838 | 4342 | 3045.792 | 49.094 | 17.981 |
| 14:33:53.055 | 23325 | 20136.432 | 47.924 | 14.201 |

这些区间不是完整无重叠的整帧分解：整帧还包含预计 vsync 到实际调度的延迟。
主要增长发生在主线程动画/回调区间；不是这几帧 GPU 完成阶段的秒级等待。
不能据此确定某个 Java/native 方法，或排除线程调度/资源争用。
同一时段 GC 日志的 stop-the-world 暂停约 0.6–1.3 ms，不足以解释 20 秒卡顿。

本地 APK 与设备 SHA256 相同：`561e2d20468a3eb775967fb91820c57449f6e258034548215c551d887e472264`。
对 ActivityUILagTest 的静态反汇编显示 RecyclerView 平滑滚动、FlexibleAdapter 入场动画、
ObjectAnimator 及 Choreographer FrameCallback。可据此缩小下一轮主线程采样范围，
但静态代码本身不是具体热点证明。当前没有运行的安兔兔进程，未获得复现期 CPU 样本。

## 回退与下一步

14:34 快照相对 14:10 的普通缺失编码仍是 0，dropped=0。
SVC/ISB/MSR 等边界仍有解释计数；次数不是耗时，不能把卡顿归因于这些边界。

优先补齐 libunwindstack 的 LoongArch64 架构支持，覆盖 local、ucontext、ptrace、DWARF 和 signal frame；
验证先用独立测试进程的回溯/转储，再验证 ART SIGQUIT 和 ANR 路径。
需同时处理 linker 中静态链接的 unwinder 和 ART APEX 的库副本；只换系统 libunwindstack.so 不够。
UX 复现时使用宿主 perf 与线程 CPU/调度采样，避免用仍会 abort 的 Android 堆栈采集入口。
修复转储崩溃能避免故障扩大，但不能据此承诺 UX 卡顿已解决。

证据目录：`logs/fallback-antutu-ux-20260925-143431/`。
关键文件：`gdb-root-cause-full.txt`、`core-symbol-buildids.txt`、`ux-frame-stages.json`、
`logcat.txt`、`anr.txt`、`analysis.json` 和 `smali/`。
原始压缩 core SHA256：`f2419735fe3db8bebc8402dc34e39cd77d381d57ace5f0d8121584848b3b5cd0`。
