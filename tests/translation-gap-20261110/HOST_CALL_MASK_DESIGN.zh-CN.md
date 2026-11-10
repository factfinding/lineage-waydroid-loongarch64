# 宿主调用信号掩码缓存（设计草稿，2026-11-10）

状态：草稿，未实现、未编译、未部署。

## 问题

`RunHostCallFromGuest`（`runtime_primitives/host_function_wrapper_impl.cc`）对每个非内存类宿主调用都执行一次
`rt_sigprocmask(SIG_SETMASK, nullptr, &mask)`。这样做只是为了一个罕见路径：宿主函数在零页地址触发
SIGSEGV/SIGBUS 时，中止这次调用并恢复入口时的掩码。三个恢复入口（`guest_signal_handling.cc:179`、
`crash_reporter.cc:54`，以及测试）都只处理 `si_addr < 4096` 的情况。

已有测量数据（`logs/native-bridge-20261025/bridge-*.log`，`tests/backend-optimize-20261103/evidence/validation/native84d-leafbench.log`）：

| 路径 | ns/次 |
|---|---:|
| 直接调用 | 3.2 |
| sigsetjmp，不保存掩码 | 12.6 |
| sigsetjmp + 掩码查询 | 169.8 |
| 完整包装调用（保守路径） | 209–223 |
| 完整包装调用（内存叶函数，不查掩码） | 53 |

掩码查询约占一次宿主调用的 75%。11 月 3 日原神采样中，UnityGfxDeviceW 每秒约 42 万次查询，
按 157 ns 估算约占该线程 7% 时间。这是估算值，不是实测份额。

## 为什么可以缓存

- 在这个移植里，客户机 `rt_sigprocmask`（arm64 与 loongarch64 都是 135 号）直接透传给宿主系统调用，
  因此宿主线程掩码等于客户机掩码。
- 客户机每次修改掩码都会经过 Berberis 的系统调用路径（RunGuestSyscall），这是一个可以观察到的更新点。
- 信号进入和返回时由内核保存并恢复掩码，在调用边界上净变化为零。
- Berberis 内部的 `ScopedSignalBlocker` 会成对恢复掩码。

## 方案

```
thread_local struct { HostSigset mask; bool valid; } g_known_host_mask;
```

1. 宿主调用入口：如果 `valid` 为真，就把缓存值复制给 `recovery.mask`，不发系统调用；
   否则查询一次并设 `valid = true`。
2. 以下情况使缓存失效（`valid = false`），或直接用已知的新值更新：
   - 客户机系统调用路径：`rt_sigprocmask`（成功后用新值更新），以及 `rt_sigsuspend`、`rt_sigreturn`、
     `clone`/新线程（新线程的 TLS 初始为无效）。
   - 名单内的宿主函数返回后。注册时（`MakeTrampolineCallable` 能拿到符号名）标记“可能持久修改掩码”的函数：
     `sigprocmask`、`pthread_sigmask`、`sigsuspend`、`sigsetmask`、`sigblock`、`siglongjmp`、`longjmp`、
     `setcontext`、`swapcontext`、`sigaction` 等。名单由 libc/libm proxy 符号表生成并审计，
     对未知的 proxy 库默认保守处理。
   - 客户机回调里再次进入的宿主调用沿用同一份 TLS 缓存。回调中客户机修改掩码，会经过第 2 条中的系统调用路径。
3. 校验模式：设置 `BERBERIS_VERIFY_HOST_MASK=1` 时，每次调用照常查询真实掩码，并与缓存做 `CHECK_EQ`。
   单元测试和 27 个应用的冒烟测试都用这个模式运行，确认没有未覆盖的修改来源。
4. 有独立开关（`berberis.host_mask_cache`），默认关闭，验收通过后再打开。

## 风险

- 某个名单外的宿主函数持久修改了掩码，之后又在另一个宿主调用里发生零页故障时，会恢复成旧掩码。
  影响只限于这条兼容性恢复路径，正常执行不受影响。校验模式用来发现这类问题。
- 现有测试 `FaultRestoresEntryMaskAndNestedRecovery`、`NestedFaultRestoresDistinctEntryMasks`、
  `SuccessMaskChangeBecomesNextFaultEntryMask` 规定的语义保持不变：恢复的仍然是入口掩码，只是来源从系统调用换成缓存。
  需要新增测试：客户机修改掩码后的下一次故障、名单函数修改掩码、回调中修改掩码、新线程。

## 之后

去掉掩码查询后，剩下的约 50 ns 来自 sigsetjmp（约 9 ns）、TLS 哈希查找和通用包装。可以继续改成给每个函数单独生成跳板，
并用信号处理函数改写 `ucontext` 来代替 sigsetjmp。这些作为第二步，单独测量。
