# General instruction coverage from application fallback records

Deployed as a library overlay on 2026-09-24 at 16:17 CST, with fallback monitoring
enabled for all ARM64 applications. The installed library is
`59e876bd87c4b7eb6f561849e746a5c322274a815dd1f1ac2948c82b753ca0e0`.
ELF build ID: `0ef605aecf6ba78c0ae0f6a2a1c51276`.
Exact library, test and benchmark binaries are archived in
`logs/jit-general-coverage-20260924/final-candidate/`.
No image was rebuilt or replaced, and no app data was cleared.

## Changes

The [multi-application review](BERBERIS_FALLBACK_REVIEW_20260924.md) identified
missing widths and variants, rather than a game-specific path. This candidate
adds or generalizes:

- Scalar FMOV S/D immediate: all 256 immediate values for each precision.
- Integer MOVI/MVNI: legal byte/halfword/word, shifted and MSL forms, plus D/2D
  bitmask constants. ORR/BIC immediate and reserved encodings remain separate.
- UMOV: every B/H/S/D lane and the correct W/X destination width/zero-register
  behavior.
- Consecutive LD1/ST1: Q=0/Q=1, one through four vector registers, all element
  arrangements, no writeback or immediate/register post-index. Q=0 loads clear
  inactive upper lanes. All LD1 memory reads finish before any destination or
  base register is committed; each memory access has a recovery entry.
- CMHS: unsigned B/H/S/D vector comparisons in all legal vector lengths.
- ADDV: B/H/S reductions with modular result width and cleared inactive lanes.
- FCMP/FCMPE and FCCMP/FCCMPE: S/D, zero/register operands, all conditions and
  immediate NZCV values. The interpreter also gains precise sNaN/FZ/FPSR
  handling for S/D comparisons. Ordinary comparisons use native FP instructions;
  NaN/FZ handling is emitted after the hot region and returns to the instruction's
  flag commit. Long returns do not assume 16-bit branch reach.
- Vector FCVTZS/FCVTZU: .2S/.4S/.2D truncation with signed/unsigned saturation,
  NaN-to-zero, subnormal handling and cumulative IOC/IXC/IDC. The interpreter
  uses the same architectural rules, with independently generated expected
  results. JIT lowering uses integer mantissa/exponent operations, avoiding
  host conversion saturation and FP-control differences.

All architectural writes remain write-through. Reserved encodings and disabled
memory translation retain rejection behavior. There is no package-specific
selection or change to guest register allocation rules.

Scalar FCVT S/D, FSQRT, ZIP, LD1R, ST2 and other unimplemented families from the
review remain future work. In particular, vector float-to-integer conversion
is now translated but its per-lane lowering is relatively large; a validated
LSX fast path is a future optimization, not a claim of this change.

The monitor's v2 table has 65,536 slots instead of 16,384, stronger full-word
hashing and evidence-only admission. Unadmitted cold/companion observations
are counted as `skipped`, separately from evidence `dropped`. Admitted words
continue accumulating all later interpretations. V1/V2 exports are readable
and translator builds remain separate. See [monitor storage and semantics](BERBERIS_FALLBACK_MONITOR.md).
There is still a finite capacity and counts begin at admission, so this is not
an exhaustive execution census.

## Correctness and build evidence

Independent fixtures use GNU Binutils 2.42 and LLVM 20.1.2 encoding agreement,
then QEMU AArch64 8.2.2 execution. No expected result comes from the Berberis
interpreter. QEMU is an independent software reference, not ARM hardware.

| Fixture | Exact encodings | Independent executions |
| --- | ---: | ---: |
| General immediate/lane/vector/memory forms | 29,886 | 119,544 |
| Floating compare and conditional compare | 408 | 351,936 |
| Vector FCVTZS/FCVTZU | 18 | 94,464 |
| Total | 30,312 | 565,944 |

Device tests compare each oracle under interpretation and both register-cache
settings: 1,697,832 corresponding executions. Checks include full vector state,
NZCV/FPSR, register aliasing, inactive lanes, signed zeros, infinities, quiet/
signalling NaNs, FZ, all conversion rounding/DN settings, unaligned/tagged
pointers, SP and wrapping V31 lists. Additional tests cover mixed integer/LBT
flag dependencies, register-cache chains, every faultable LD1 word before
writeback, reserved forms, disabled memory, and a >128 KiB region returning
from a distant cold comparison stub.

- 1,145 ordinary device tests passed; one opt-in cross-exec case is skipped in
  that pass and then passed separately (1,146 distinct cases).
- 30 LoongArch assembler tests passed, including independent LLVM encodings for
  the new unsigned LSX comparisons, BGEU/fixup and double FP comparisons.
- Six offline monitor/report tests passed. The isolated dispatcher fixture
  checks 10,000 FRINTX attempts, correct results, actual rejection/cache-entry
  evidence, zero evidence drops, and absence of an unadmitted supported ADD.
- Library, device tests and microbenchmark built with `-j8`; product makefile
  validation (`m -j8 nothing`) passed.
- Generated general oracle reproduced byte-for-byte after generator cleanup.

An old modified-immediate rejection test expected legal MOVI forms to fail;
it now checks execution results. One earlier full run also failed a persistence
fixture's assumption that nonblocking Store always enqueues. Isolated old-test
repetition did not reproduce that failure. The fixture now waits for startup
and retries only an explicitly counted admission drop, failing on rejection,
missing accounting or a queued write that fails to persist. Production cache
behavior is unchanged. The focused case passed 300 consecutive repetitions
and the final full suite/cross-exec checks passed.

Validation paths under `logs/jit-general-coverage-20260924/`:
`release-validated/`, `release-monitor-dispatch/`, `final-assembler-tests.log`,
`final-reporter-tests.log`,
`oracle/`, `fp-oracle/`, `vector-fcvt-oracle/`, and `product-check.log`.
Generators and invocation details are in [the oracle README](../tests/general-simd/README.md).

## Performance and limits

Measurements use the same 4 KiB-page LoongArch host, CPU 0 pinning and alternating
runs. Recording is disabled for performance comparisons. These microbenchmarks
measure instructions in repeated regions, not application loading times or
frame rates. The interpreter reference is the candidate's semantics-correct
interpreter; it is not a whole-application baseline.

| Hot path | Interpreter ns/instruction | JIT ns/instruction | Speedup |
| --- | ---: | ---: | ---: |
| FMOV D / MOVI constants | 15.570 | 0.623 | 25.0x |
| UMOV D lane | 32.540 | 0.351 | 92.6x |
| CMHS .2D / ADDV | 62.268 | 0.629 | 99.0x |
| LD1 / ST1 vector lists | 30.104 | 2.996 | 10.0x |
| FCMP D / FCCMP D | 33.254 | 1.728 | 19.2x |
| FCVTZS .4S | 88.691 | 20.134 | 4.4x |
| FCVTZU .2D | 63.123 | 8.673 | 7.3x |

Three alternating rounds per new path; raw results are in `final-microbench/`.

Five alternating rounds over eight compiler-generated ARM64 workloads passed
all checksums and the 3% **steady-state** gate. Final steady-state changes range
from -0.95% to +0.56%, with recording and persistent cache explicitly disabled
in the runner. First-call medians are more variable (-28.3% to +10.7%); this
measurement does not establish an application startup improvement. Raw results
and absolute timings are in `final-workloads/`.

The first integer-only comparison lowering slowed the already-supported scalar
FCMP S microbenchmark by 256%. Native comparison plus cold exception handling
reduced that to **+3.38%** in nine paired rounds in the same executable:
1.2409 ns/instruction before, 1.2828 ns after. This small remaining cost buys
correct guest FPCR/FPSR handling; it is an explicit local regression and does
not pass a 3% gate. Its 64-instruction generated region grows from 4,896 to
18,208 bytes and compilation costs about 96% more. The extra code is mostly
cold semantic handling; future work can share those stubs. Do not describe all
microbenchmarks as regression-free.

Separate executables initially suggested a 13.7% slowdown in an unchanged
one-instruction early-exit control. Nine same-executable paired runs verified
byte-identical generated code and measured only +0.13%; GPR and logical
controls likewise measured +0.12%/-0.59%. This isolates executable-layout
sensitivity from backend changes. See `paired-controls/` and
`paired-fcmp-s-final/`; the intermediate comparison results are retained.

The two-million-FRINTX dense-fallback diagnostic (five alternating runs) measured
337.873 ms for the preceding v1 library with recording off and
338.861 ms for this candidate off (+0.29%). Recording costs
787.890 ms (+132.51% versus candidate off); v1 recording took
765.134 ms, so v2 recording is 2.97% slower on this one-word
stress loop. Evidence admission improves retention under cold-start pressure,
not the cost of recording every hot fallback. Keep recording off for ordinary
performance comparisons. See `dense-monitor.json` and
`final-dense-monitor-progress.log`.

In-game benefit and post-deployment fallback reduction remain unmeasured.

## Deployment verification

The overlay and Android-mounted library hashes both match the archived
candidate above. Waydroid was restarted as desktop user `noctis`; Android
reached `sys.boot_completed=1`. Zygote and system_server map the installed
library. At 16:20 CST, the crash buffer is empty, system_server remains PID 464
with start count 1, and the host boot ID remains
`10d5121f-9738-4b42-ba33-762bf10034c3` (no host reboot).

The exact archived test binary passed 1,145 ordinary tests again, followed by
the separate cross-exec cache test. An ARM64 dispatcher fixture then used
`/system/bin/berberis_program_runner_arm64` without a private library path or
monitor-enable environment override. The live property enabled a v2 file with
the installed build ID, all 10,000 FRINTX attempts and zero evidence drops;
the supported ADD companion was not admitted.

The initial application export retains 21 current-build process profiles from
14 packages, 643 admitted opcode words, and zero dropped evidence events.
Its 158,363,307 deliberately skipped cold/companion observations are separate
from evidence drops. Older v1 records remain in the same export; use
`deploy/initial-records/current-build-summary.json` for the current build.

After the empty 16:20:08 crash-buffer check, Instagram's background boot
receiver process (PID 4107) reported `setjmp checksum mismatch` at 16:20:32.
The all-buffer log identifies the package. The prior v1 deployment also had
unresolved background Instagram fatal reports, but equivalence to this error
and causality from this candidate are not established. This deployment does
not validate all application behavior. See `deploy/all-after.log` and
`deploy/final-status.json`; Android system_server and the host stayed running.

Final settings retain `berberis.fallback_monitor=1`, integer IR, persistent code
cache and prewarm enabled, with 128 MiB disk / 16 MiB memory cache limits.
The monitor property is nonpersistent; a later Waydroid restart requires
enabling it again. Deployment and verification evidence is archived in
`logs/jit-general-coverage-20260924/deploy/`.

Rollback library:
`/var/lib/waydroid/deploy-backups/20260924-161755-general-coverage-monitor-v2/libberberis_arm64.so`
(SHA-256 `bf493a7b094da81511e0fa2ac4cda3a495788f4a16a62db414e823a194273add`).
No image was rebuilt/replaced and no application data or old profiles were
cleared.
