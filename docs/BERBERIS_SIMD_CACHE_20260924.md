# General SIMD coverage and persistent-cache ownership

Date: 2026-09-24. Validated development library, deployed at 12:42 CST.
No image rebuild, application data deletion, or runtime-property change. Genshin was stopped for
isolated device tests, under the existing authorization to exit it for testing.

## Changes

The three instruction gaps observed in the Genshin capture are now handled as
families, without game names, guest addresses or application-specific patches:

- XTN/XTN2: 16→8, 32→16 and 64→32-bit lanes, using LSX even-lane picks.
  XTN clears the upper half; XTN2 preserves the lower half, including Vd=Vn.
  Full vector results write through to ThreadState and refresh mapped vectors.
- Fixed-point SCVTF/UCVTF: signed/unsigned W/X to S/D, all legal fractional-bit
  counts (1..32 or 1..64). Convert directly to the target precision, then scale
  by an exact normal power of two. Reserved and unsupported FP16 encodings
  continue to fall back. Existing unscaled conversion behavior is retained.
- LD2: seven vector shapes, no writeback / immediate / register post-index.
  All memory is read before either vector or the base is committed. Both
  fault sites, TBI, unaligned accesses, SP and V31/V0 wrapping are covered.

Independent execution also exposed two old interpreter errors in fixed-point
integer-to-FP conversion: reading `cpu.x[31]` instead of WZR/XZR, and conversion
through double before float, which double-rounds some 64-bit inputs. These are
fixed for the corresponding interpreter paths.

Cache changes:

- A CLONE_VM process child with a different PID can no longer replace the
  parent address space's cache slot. It bypasses the optional persistent cache.
  True fork children reset the copied runtime slot through libc atfork and the
  guest raw-clone path, leaving the parent's worker intact. Ownership checks
  use the actual kernel PID rather than bionic's shared cached-PID TLS.
- Newly compiled records still reach disk, but their decoded copies cannot
  evict prewarmed/demand records. Replacement of a stale record with the same
  key remains supported; demand reads retain normal bounded LRU eviction.
- Worker I/O quiescence for fork is scoped to individual identity checks and
  shard writes instead of one entire batch. Descriptors remain protected by
  the fork lock; foreground cache lookup still does not wait for this I/O.

The old code failed `SharedVmChildCannotReplaceRuntimeCache` with exit status
4 (parent cache pointer changed), and failed the write-admission test with 13
resident evictions. Both pass after the changes. This establishes a reproducible
route to duplicate instances, not proof that it was the only cause in Genshin.
Disk quota remains 128 MiB and decoded residency 16 MiB per owned cache.
No change claims to eliminate all late demand reads or disk rewrite amplification.

## Validation

- GNU binutils 2.42 and LLVM 20 agree on 1,233 ARM64 instruction encodings.
- QEMU 8.2.2 independently produces 56,484 execution cases over 411 forms,
  precision/sign boundaries, register aliases and all four rounding modes.
- The device checks those cases in the interpreter and JIT with vector/GPR
  mapping off and on. Hardware cumulative exceptions are included in hashes.
- 871 regular device tests passed; the separate fresh-exec relocation/cache
  test passed as well (872 distinct tests). LD2 guard-page tests verify that
  faults on either load leave both destinations and base writeback untouched.
- 27 LoongArch assembler tests passed on the host, including the new LSX words.
- Library, runtime tests and microbenchmark builds completed with `-j8`;
  `m -j8 nothing` product-configuration validation passed.

Reproducible source fixture and regeneration command:
[`tests/simd-fixed/README.md`](../tests/simd-fixed/README.md).
Evidence directory: `logs/jit-genshin-general-20260924/` in the workspace.
`before/` and `changes.patch` isolate this turn from the many pre-existing,
uncommitted project changes. Temporary experiments and oracle executables
remain in logs, not in the integration source tree.

## Performance evidence

Five alternating interpreter/JIT runs, pinned to logical CPU 0, 100,000 region
iterations each (64 guest instructions per iteration), matching checksums:

| Instruction family | Interpreter ns/instruction | JIT ns/instruction | Speed ratio |
| --- | ---: | ---: | ---: |
| XTN / XTN2 | 44.2667 | 0.4742 | 93.35× |
| Fixed SCVTF / UCVTF | 19.8128 | 0.8739 | 22.67× |
| LD2 | 75.4749 | 0.7011 | 107.65× |

These are repeated-instruction microbenchmarks against the candidate's own
interpreter, not whole-application speedups. The ordinary 23-scenario regression
script also passed its 3% gate; instruction count/host-code sizes of those
unchanged scenarios are unchanged. Its baseline was pinned while that script's
candidate run was not, so apparent improvements there are not attributed to
these source changes.

The initial candidate's five-round, CPU-pinned comparison over eight independent
ARM64 workload families passed all checksums in cache-off, cold and warm modes.
Cache-disabled steady-state changes ranged from -0.35% to +0.48%. Warm first-call
results varied (-23.05% to +28.96%); there is no claim of universal startup speedup.
The final ELF is rechecked separately because source formatting changes embedded
CHECK line numbers and the exact translator/cache build identity.

The final candidate's three-round repeat (`final-workloads/summary.json`) also
passed the cache-disabled 3% regression gate and all eight cold/warm result
checks. The largest cache-disabled slowdown was 0.77%; all warm steady-state
changes were within 0.77%. A cold RLE result was 5.97% slower (about 1.05 ms),
where the first candidate's five-round result was unchanged; a focused ten-round
cold-cache repeat (`cold-rle-control-summary.json`) measured only +0.16%
(17.527 ms baseline versus 17.554 ms candidate), with all checksums correct.
The isolated short run did not establish a persistent cold-cache regression.

An existing relocation test occasionally treated a permitted nonblocking cache
miss as failure (also reproduced with the runtime cache disabled). Its fixture
now retries only transient misses, failing immediately on a new demand-read
request or a rejected record. The formerly flaky branch-relocation test passed
100 consecutive iterations. This changes test synchronization, not production
lookup's nonblocking policy. The microbenchmark runner now also isolates test
configuration from persisted application cache/profiling settings.

## Independent floating-point-state observation

The deployed native libm `fetestexcept()` reads FCSR Cause[28:24] instead of
sticky Flags[20:16]. A rounded conversion followed by exact multiplication
leaves raw FCSR `0x00010000` while `fetestexcept()` returns zero. This is a
separate native-library issue, not evidence that the JIT's arithmetic lost its
exception. The bit layout agrees with the primary
[glibc LoongArch FPU definitions](https://github.com/bminor/glibc/blob/master/sysdeps/loongarch/fpu_control.h).

This candidate does not change libm or the guest MSR/MRS FPCR/FPSR plumbing.
The oracle test programs and reads FCSR directly, restores the saved host state,
and explicitly tests lowering rather than claiming end-to-end guest FPCR/FPSR
support. The native-library issue should receive its own ABI/runtime validation.

## Deployment implications

This library was installed in the Waydroid system overlay at 12:42 CST.
Android reached `sys.boot_completed=1`; its mounted library hash matches the
validated artifact, and zygote maps the replacement. The post-restart device
suite passed 871 tests plus the separate cross-exec reuse case. The Android
crash buffer is empty and the host boot ID did not change. Exact translator
build ID is part of cache identity, so the new library will not execute records generated
by the previous build. They are replaced through the normal bounded cache path;
manual cache or application-data deletion is unnecessary. Actual Genshin
frame-time improvement, worker count, hit rate and write traffic still require
measurement after deployment and cache repopulation.

Final library SHA-256:
`9804f691a4da28da4814323d00a66ed591f512c47fccc33986aea0ad1082e2f1`.
A copy, together with the exact validated tests and microbenchmark, is in
`logs/jit-genshin-general-20260924/candidate/`. Final correctness and fresh-exec
logs are in `validated/`; host assembler checks are `assembler-tests.log`.

Deployment evidence: `logs/jit-genshin-general-20260924/deploy/`.
Rollback library: `/var/lib/waydroid/deploy-backups/20260924-124245-simd-cache/libberberis_arm64.so`
(SHA-256 `df9ca1bdc8f15e38267b74c3a8e28cdc6eac2adba991ddc1df46157499802ab0`).
