# Genshin cache use and current execution profile

Date: 2026-09-24. Read-only observation of the running game; no restart,
property change, code patch, debugger attachment or cache deletion.

## Identity and capture

- Package: `com.miHoYo.Yuanshen`, host PID 12535, Android PID 7884.
- Installed Native Bridge SHA-256:
  `df9ca1bdc8f15e38267b74c3a8e28cdc6eac2adba991ddc1df46157499802ab0`.
- Matched symbol build ID: `0bd2ae8f6963ca8711c6a611b56cb217`. Local symbol and
  stripped ELF executable segments match; the device file hash and mapped inode
  were checked before reading counters.
- Host boot ID: `10d5121f-9738-4b42-ba33-762bf10034c3`, unchanged during capture.
- Thirty seconds of `cycles:u` at 99 Hz, 15,236 samples, plus 31.05 seconds of
  one-second thread/GPU/counter observations, starting at 11:25 CST.
- A later screenshot shows the character on the Mondstadt bridge in the open
  world. This was not an application startup or loading-screen capture.
- Evidence: `logs/genshin-cache-profile-20260924/`; the remote capture is
  `/home/noctis/genshin-cache-profile-20260924-112500/`.

## Persistent cache is used, but reuse is limited

The global active cache pointer initially reported **63 hits**, 157,088 misses,
8,786 prewarmed records and about 16 MiB of decoded resident allocations. These
are cumulative counts for that cache instance, not unique regions or measured
startup time saved. During the 31-second window it recorded zero additional
hits, 490 misses, 125 disk-record reads, 313 queued stores and 284 evictions.
Reading/decompressing a record is not the same as successfully loading its code.

Thread inspection then found **two cache instances in the same game process**:

| Worker host TID | Successful loads | Misses | Resident bytes (later snapshot) |
| --- | ---: | ---: | ---: |
| 12536 | 366 | 306,384 | 16,777,148 |
| 13763 | 77 | 161,552 | 16,776,529 |

Both have the current Android owner PID, the same app-private cache directory,
and configured 128 MiB disk / 16 MiB resident budgets. The first worker was idle
in the observation interval; the second was active. Thus the initially reported
63 hits understated observed process-wide use: the two retained instances
confirm **at least 443 successful loads**, approximately **0.095% of their
recorded cache lookups**. That percentage is not an execution coverage metric.
Counts were read without suspending the game and are not one atomic transaction.

The counters were located using the exact library's `stats()` disassembly.
For the additional sleeping worker, its futex address matched `Impl::wake` at
offset 240; owner PID, options, directory, resident fields and counter layout
were independently checked. No function was invoked inside the game.

Disk storage contained 64 v2 shards totaling 61,599,849 bytes (58.75 MiB), plus
a 524,368-byte history. The disk quota is not full. The two near-full decoded
caches together use roughly 32 MiB, showing that the configured 16 MiB budget
is currently enforced per instance and is not a strict per-process bound in
this observed lifecycle. Why the older instance remains needs investigation.

The low hit rate requires further attribution. Resident eviction, records
arriving after foreground JIT has already run, history selection, mapping
identity and invalidation can all affect reuse; these measurements do not
assign a fraction to each cause. A cache file or prewarm count alone must not
be reported as executable-code reuse.

## Current CPU and graphics evidence

Percentages below are period-weighted **user-cycle samples**, not percentages
of wall time. Thread CPU occupancy separately uses scheduler/proc counters.

| Observation | Result |
| --- | ---: |
| UnityMain CPU occupancy, one logical CPU = 100% | 93.71% |
| NativeThread CPU occupancy | 83.28% |
| UnityMain generated executable-memory samples | 52.65% |
| UnityMain named interpreter/decoder samples | 35.14% |
| Whole-process generated executable-memory samples | 43.66% |
| Whole-process named interpreter/decoder samples | 35.36% |
| GPU busy, one-second observations | mean 14.31%, range 0–92% |

The main thread spent 29.10 seconds running and 0.63 seconds waiting on the run
queue over the 31.05-second interval. Its major interpreter symbols include
`DecodeSimdFp`, `DecodeInstruction`, `InterpretBatch`, `AdvSimdThreeSame` and
`AdvSimdTwoRegMisc`. Rendering threads also consume CPU, but this interval does
not show sustained GPU saturation. Brief GPU peaks and synchronization costs
are not excluded by coarse busy readings.

The dominant sampled costs are translated execution and substantial interpreter
work. The profile does not support treating foreground IR compilation as the
main steady-scene bottleneck. Sparse new compilation still occurs: 313 hot-tier
upgrades and 173 ordinary region installations were counted. Existing interpreted
entries can run repeatedly without incrementing the new-JIT-failure counter;
the four new failures in this window do not imply low interpreter execution.

There are no call chains or contemporary guest JIT names, so generated addresses
cannot yet be assigned to specific game functions and helper costs cannot all
be charged to their callers. These data do not predict a whole-game speedup.

SurfaceFlinger later supplied 64 valid desired/ready timestamps, spaced about
55 ms apart (roughly 18.2 updates/s). Its actual-presentation column was `-1`;
this is not a measurement of physical display presentation FPS.

## Instruction evidence and remaining work

A separate bounded 15-second capture samples user registers of UnityMain and
NativeThread. Only audited straight-line decoder-entry spans are used: after
the raw opcode is loaded into LoongArch `r27` or `r23`, before either register
can be repurposed. LLVM and GNU ARM64 disassembly agree on all 18 distinct
observed encodings. Examples relevant to remaining coverage:

- `0x0ea12842`: `XTN v2.2s, v2.2d`; current explicit XTN lowering covers `.4H`.
- `0x1e03c142`: `UCVTF s2, w10, #16`; the special fixed-point lowering covers
  `Dd, Xn, #64`, not this form.
- `0x0c408800`: `LD2 {v0.2s, v1.2s}, [x0]`; the current structure-load paths
  cover selected LD1/LD4 forms, not this interleaved 64-bit form.

Other sampled instructions already have JIT implementations. Interpreter
batching can execute supported neighboring instructions as well, so the sample
list must not be treated as a list of entirely unsupported opcodes or as dynamic
instruction counts. Validate each exact form and region boundary before changing
lowering; preserve independent encoding and semantic checks.

The active cache worker also consumed 5.41 CPU seconds (17.45% of one logical
CPU) during the first capture. A separate 15.24-second per-thread I/O interval
recorded 39,116,800 storage-write bytes for that worker; the old worker did no
I/O. This confirms cache-side work, without attributing all game writes to it.
Shard replacement copies existing payloads and identity verification parses
mapping metadata; reduce their repeated work after measuring it directly.

Priorities from this scene are remaining SIMD/floating-point fallback coverage,
then cache lifecycle/reuse and write costs. Background hot compilation remains
useful to investigate for first encounters with new code, but this steady-scene
capture does not establish it as the largest opportunity.

All perf samplers finished. The final process check reports `TracerPid=0` and
the game remains running. No optimization or deployment was performed.
