# FP effect IR and bounded deferred writeback


## 2026-09-28 18:56 FP IR / 受限延迟写回候选已部署

按用户要求安装冻结候选 **0a8db1e789665e832211f394840ae8e5af2fe14a01d668cbc44f1fef9ad3f9d7**，
build ID `9e8681a59de18f8713ff1c6f43c75f97`。安装时间18:52:09，验收18:56:16 CST。
部署后3,955常规测试通过、2个opt-in跳过，独立跨exec及实际安装库8类ARM负载全部通过。
Android boot=1，框架PID 206/252/484（zygote64/surfaceflinger/system_server）稳定，
前两类需映射库的进程zygote64/system_server已映射新库；最终crash buffer为空。
58个固定文件、生成启动属性、30包/UID检查通过；64 MiB/ahead=1/monitor=0保持。
仅替换库overlay并重启Waydroid，未清数据/缓存/记录，9月26日完整镜像不变。
宿主boot ID `4e694abe-6228-48c6-a690-9b0c80a2add3`未变。

回滚目录 `/var/lib/waydroid/deploy-backups/20260928-185204-fp-writeback/`，
`rollback-library.py`恢复上一版 **efc7**；旧库和记录归档均下载SHA校验。
停止noctis会话后以root运行脚本，再以noctis启动会话并及时打开界面，恢复同目录
`saved-runtime-properties.json`。历史提前安装崩溃、Instagram/Play启动ANR原因未处理。
证据 `logs/jit-fp-writeback-20260928/{deploy,installed-full-suite,installed-cross-exec,installed-workloads,deployment-verified}/`。
后续FP span优化在 `logs/jit-fp-span-20260928/` 单独开展，不能把新工作区候选当成安装库。

Date: 2026-09-28. Source implementation and isolated device validation; this
candidate has **not** replaced the installed system bridge. The installed
bridge remains the previous integer SIMD IR build `efc700a1…`.

## Implementation

The existing hot-tier IR now admits ordered scalar/vector S/D floating-point
nodes: arithmetic and fused forms, compares/selects, conversions, rounding,
min/max, estimates and sign operations already handled by the Lite emitter.
Each node retains its original encoding, register-bank writes and FPCR/FPSR/
NZCV effects. Integer/vector facts survive unrelated FP operations, while
written destinations lose their old facts. FP lowering and exception order
remain intact, even if the result is immediately overwritten. There is no
fast-math, reassociation, FP constant evaluation or dead-FP elimination.
This representation is still an extension of the compact region IR, not SSA,
a whole-region allocator or a new floating-point code generator. Existing
legacy scalar FP semantic limits have not been fixed by wrapping them in IR.

Audited pure integer and integer-SIMD IR spans can retain updated values in the
existing reserved cache registers. Dirty GPR and vector masks replace a
ThreadState store after each update; a synchronization point writes each dirty
register once. Nonconstant integer immediates can produce directly into their
cache destination, removing the extra temporary-to-cache dependency. Uncached
registers still write through. The cache selection and reserved-register ABI
are unchanged, including SP's separate meaning and full Q=0 zero extension.

Normal exits, branch/helper/system/FP boundaries and unmodeled instructions
synchronize state. Internal entries start clean: linear-path flushes precede
the bound target label, and branching predecessors have already flushed.
Backedge signal polling retains its original placement after synchronization.
Asynchronous signals queue until a safe exit. The SIGUSR1 fixture uses a
test handler to set the real pending flag; it is not an end-to-end guest
sigaction/sigreturn validation. Raw pre-recovery debug dumps may see stale
ThreadState values; guest-visible recovery occurs at the generated exit. No cross-region dirty-state
calling convention is introduced, and flags/FPCR/FPSR are not deferred.
Floating-point destination writes themselves still use the existing lowering.

Ordinary integer memory IR may carry dirty registers across an access. Each
access records the exact dirty masks in its out-of-line recovery exit. A fault
restores those cached values before reporting the original guest PC; a load
uses a temporary until it succeeds, preserving a dirty old destination on
failure. Successful memory writes are not rolled back. Other memory forms
remain synchronization boundaries. The snapshot is emitted recovery code,
so existing persistent-code recovery relocations carry it across reload/ASLR.
There is no host-PC table describing every arithmetic instruction; recovery is
bounded to the existing access sites and synchronized exits.

The hot integer-IR gate and 256-instruction cap remain. Independent compiler
controls are `enable_fp_ir`, `enable_deferred_writeback`, and
`enable_recovery_snapshots`, all enabled within that existing gate. No new
Android property or guest ABI is introduced. Persistent configuration keys
now include these controls and `enable_simd_ir`; the library build ID continues
to separate old generated code. The disk record format remains v3.

## Validation

- Library, tests and microbenchmark build with at most `-j8`.
- 320 independently assembled AArch64 forms pass the host FP-effects decoder
  probe; 288 GNU/LLVM cross-assembled QEMU executions provide independent FPSR
  expectations across rounding modes, FZ/DN, zero/denormal/infinity/NaN inputs.
- Device tests cover separate GPR/vector facts, width/alias/SP rules, every
  prefix, mapped/unmapped and LBT/software modes, forward joins/backedges,
  system/FP boundaries, direct versus emitting analysis and real signals.
- The coalescing test reduces 32 architectural stores to two synchronized
  stores. Real PROT_NONE load/store faults verify that ThreadState is stale
  at the fault and correctly restored by the snapshot; later writes must not
  execute. A separate disk-reload test executes this recovery at a new mapping.
- Initial FP testing exposed the older interpreter's incomplete FPSR updates.
  Both old Lite and new IR match the independent ARM oracle; expectations were
  replaced with that oracle, without masking or ignoring exception bits.
- Full suite: **3,955 pass**, two opt-in cases skipped. Standard workflow also
  completes 23 microbench controls and perf-stat collection. The final frozen test binary also passes all 3,955 ordinary cases. The
  separate cross-exec parent/child fixture passes at different guest and host
  addresses; the child hits three records and queues/writes none. The separate
  opt-in bundle-call workload was not run.

The full suite does not globally force fallback monitoring off: those fixtures
need their own settings. Benchmark environments alone disable monitoring,
profiling and persistent disk caching, while ordinary in-process JIT stays on.

## Performance and costs

The same final executable, CPU 0, five alternating pairs and ten million
executions per case compare all three new controls off/on. Each sample also
includes 300 fresh translations; installation is outside compile timing.
Negative execution percentages mean less elapsed time, not throughput gain.

| Constructed region | Execution change | Generated bytes, off → on | Compile µs, off → on |
| --- | ---: | ---: | ---: |
| Repeated integer updates | -50.59% | 1056 → 296 | 17.69 → 12.36 |
| Repeated live vector updates | +1.43% | 1316 → 1068 | 38.91 → 24.13 |
| Integer facts through FP | +2.90% | 1052 → 792 | 20.18 → 14.02 |
| Live FP arithmetic | -0.23% | 15368 → 15240 | 122.66 → 72.58 |
| Arithmetic across integer memory | -30.46% | 1248 → 932 | 15.03 → 17.43 |

The integer chain defers 64 updates into two stores. The memory case defers 48
updates into one normal-path store plus 16 cold fault snapshots; compilation
there increases 15.95%. Vector store elimination and preserved FP facts do not
by themselves guarantee a speedup: those two constructed cases are slightly
slower despite smaller code. Existing FP arithmetic cost is essentially unchanged.

All 29 established controls pass the 3% execution regression gate in five
alternating pairs, one million executions each: changes range from -38.07%
to +2.54%. Compilation is not universally cheaper. Examples (µs, off → on):
GPR cache 17.55→19.50 (+11.11%), logical cache 18.49→20.92 (+13.14%), early-exit
cache 18.93→26.22 (+38.48%), integer identities 10.82→12.76 (+17.89%), and
integer constants 11.91→13.68 (+14.85%). These costs apply to selected hot
compilation; broadening decode and region analysis is not free.

Five alternating isolated-library pairs use the same compiler-generated ARM64
ELF and independent native/reference checksums. All eight workloads pass:

| Workload | Steady elapsed change |
| --- | ---: |
| decimal_parse | -9.29% |
| hash_bytes | -3.62% |
| rle_expand | -3.25% |
| pointer_chase | -0.87% |
| vector_mix | +0.15% |
| float_dot | -0.19% |
| indirect_calls | -0.59% |
| atomic_update | -0.33% |

Every checksum is correct; all eight steady-time comparisons pass the 3% gate.
First-invocation medians range from -2.68% to +3.54%, so this is not a universal
cold-start improvement. Five open-source comparisons are recorded below.

Five previously built open-source workloads use identical ARM64 ELF/input,
five alternating fresh-process pairs, three calls per process, and native
LA64 checksum references. Warm medians use the final two calls (ten samples
per variant). All **165 calls** validate, and every comparison passes the 3%
execution gate:

| Workload | Old bridge, seconds | Candidate, seconds | Warm change |
| --- | ---: | ---: | ---: |
| montecarlo | 0.198925 | 0.197640 | -0.65% |
| lu | 1.145259 | 1.146057 | +0.07% |
| fft | 2.861085 | 2.850936 | -0.35% |
| IndirectAddressing-dbl | 1.159004 | 1.166052 | +0.61% |
| lzma | 0.562427 | 0.539490 | -4.08% |

LU/FFT/Monte Carlo/indirect addressing are effectively unchanged in this
measurement. LZMA improves modestly. These are single-thread kernel results;
they neither predict game FPS/new Geekbench scores nor close the large native
versus translated floating-point gap.



IR node size grows from 120 to 136 bytes on the 64-bit host, at most 4 KiB extra
node storage at the current 256-instruction cap. The two dirty masks add eight
bytes to each pending recovery-exit description (actual struct padding may
absorb some of this); recovery stubs gain stores only when dirty state exists.
These are compiler/recovery costs, not an increase in every cache record's
fixed header. No performance claim is made from code size alone.

The first implementation saved stores but kept a serial copy from temporary
to cache after arithmetic. Its mixed-memory microbench slowed about 12%.
That evidence is retained in `ab-new/` and `ab-long/`; the final emitter writes
eligible arithmetic directly into cached destinations. The improved candidate
must be evaluated using its own timings above, not the superseded results.

## Artifacts and reproduction

Candidate library SHA-256:

```text
0a8db1e789665e832211f394840ae8e5af2fe14a01d668cbc44f1fef9ad3f9d7
```

Build ID: `9e8681a59de18f8713ff1c6f43c75f97`. Matching unstripped symbols are
retained with the frozen candidate. Evidence is in
`logs/jit-fp-writeback-20260928/`: baseline/candidate binaries, initial and final
builds/tests, independent encodings/oracle, each raw benchmark sample, source
before/after and the task-only diff. The workspace had pre-existing uncommitted
changes; they are preserved, with no commit or push.

[Reproduction helpers](../tests/fp-ir-writeback/README.md) explain the decoder,
oracle, compiler switches and same-executable comparisons. Isolated bridge
comparisons use `scripts/run-berberis-workloads.py` and
`tests/simd-ir/run-workloads.py`.

This is not a full image release, new Geekbench run, game frame-rate measurement
or fix for the earlier application ANRs/startup crash. No deployment, Waydroid
restart, application-data/cache clearing or global property change occurred.

Final read-only checks confirm host boot identity and installed library are
unchanged, Android boot completed remains 1, and all Berberis properties equal
the task baseline: 64 MiB, ahead=1, monitor=0, disk=128 and cache/prewarm/IR/
bundles=1. See `final-state.json` and the before/after snapshots. This does not
constitute an application restart or fresh cold-start/crash-buffer validation.
