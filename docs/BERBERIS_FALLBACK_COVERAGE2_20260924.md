# General fallback coverage, second batch — 2026-09-24

Status: **library deployed at 18:04 CST on 2026-09-24**. The installed library is
`4ce4b5c36a4cffe79dddfeb157cc106d2130e634a8bde16b1c6c59f260dadc3c`,
and live fallback recording remains enabled. No image was rebuilt or replaced.

This batch follows the [current-build multi-application review](BERBERIS_FALLBACK_REVIEW_V2_20260924.md).
It adds general instruction support, without application-name special cases.
The recorded attempts are evidence of reachable interpreter work, not a CPU-time
profile or a prediction of application speedup.

## Implemented instructions

| Family | Coverage and safeguards |
| --- | --- |
| ADC/ADCS/SBC/SBCS | W/X, zero registers, NGC/NGCS aliases, carry-in/out, overflow, complete NZCV and register overlap |
| LDR/LDRSW literal | W/X/S/D/Q, signed imm19 extremes, persistent guest-address relocation, both fault points of Q loads; PRFM remains a hint |
| Scalar FCVTZS/FCVTZU | S/D to W/X, saturation and fractional boundaries, signed zero/NaN/subnormal handling, cumulative IOC/IXC/IDC, FZ/DN/rounding controls, discarded results |
| CMEQ | All legal vector element/Q combinations, register and zero comparisons, scalar D forms; reserved shapes rejected |
| REV32 | B/H elements in 64-bit and 128-bit vectors |
| UMAXP | Unsigned B/H/S pairwise maxima, both Q widths, source/destination overlap |
| LD1R | B/H/S/D, both Q widths, no writeback and immediate/register post-index, SP, TBI, unaligned pointers, aliased base/index |

All architectural GPR/vector updates remain write-through. Short vector results
are normalized before `StoreV`; unaudited partial writers stay excluded from the
SIMD cache. Memory faults leave the destination and writeback unchanged. Literal
loads use `LiGuest` relocation records, not process-specific absolute constants.

Independent testing also exposed a missing scalar `CMEQ Dd,Dn,#0` decoder entry.
It is now decoded and interpreted correctly. Scalar truncation now explicitly
maintains the same FP exception state as the vector integer-bit conversion path.
The D-to-W interval between INT32_MIN-1 and INT32_MIN truncates to INT32_MIN with
IXC, rather than being incorrectly classified as overflow.

## What “cold path” means here

The existing W-from-S conversion has a native fast path for ordinary finite
values with magnitude at least one and below the saturation boundary. Explicit
fraction-bit checks account for IXC. Small values, NaNs and saturation cases use
the exact integer algorithm emitted **inside the same generated region**, after
its hot body. Direct LoongArch branches enter that code and return to the original
continuation. There is no interpreter call, runtime dispatch, recompilation or
new translation-cache boundary on this path.

This layout keeps ordinary execution dense, but does not make the exceptional
work free: code size and compilation cost increase, and frequent exceptional
inputs can spend more time in the cold path. A 260-instruction mixed IR region
forces both paths with cached GPR destinations, subnormals, NaNs and overflow,
and verifies that execution returns to the end with correct registers and FPSR.

## Correctness evidence

- 1,202 ordinary device tests plus the separately enabled cross-exec test: **1,203**
  distinct passing cases. The default suite skips the cross-exec case because it
  requires its own cache/environment; the second invocation passes it.
- 31 LoongArch assembler tests and 18 ARM64 decoder tests pass.
- GNU Binutils 2.42 and LLVM 20.1.2 independently agree on ARM64 encodings; the six
  new LSX emitter encodings were independently checked against LLVM.
- New expected execution data: 386,048 carry cases, 137,472 scalar conversion
  cases and 600 additional general-SIMD cases: **524,120** AArch64 QEMU executions.
  Device tests check interpretation and both register-cache configurations
  independently against those expected fingerprints. QEMU 8.2.2 is an independent
  software reference, not physical ARM hardware.
- 84 literal encodings cover W/X/LDRSW/S/D/Q, positive/negative/zero offsets,
  immediate extremes and zero-register destinations. Expected loads come directly
  from memory bytes, with separate sign-extension and full-state checks.
- Recovery tests cover every new load width, both halves of Q loads, writeback,
  tagged pointers, reserved forms and disabled memory. Cache relocation protects
  the original mapping against access before executing the restored code.

Generators: [`tests/carry`](../tests/carry/README.md),
[`tests/scalar-fcvt`](../tests/scalar-fcvt/README.md),
[`tests/literal-load`](../tests/literal-load/README.md), and
[`tests/general-simd`](../tests/general-simd/README.md).

## Performance and limits

The reference library is the preceding September 24 build (`59e876bd...`). Measurements
use private binaries/libraries on the 4 KiB LoongArch host, pinned to one CPU,
with persistent code caching and fallback recording disabled **only in those
benchmark processes**. The device-wide recording property remains `1`.

The initial split-executable microbench comparison showed apparent regressions
in four existing controls, and a speedup in an unchanged early-exit control.
Their generated machine code was subsequently verified byte-for-byte identical
using a single executable containing both backends. Seven alternating rounds
then measured changes between -0.054% and +0.292%. These split-binary timing
artifacts are not attributed to instruction-generation improvements/regressions.

One actual tradeoff remains explicit: complete W-from-S FP exception handling
costs more than the previous incomplete path. After preserving native conversion
and moving exceptional work out of line, the dedicated paired 64-conversion
benchmark measures 0.9762 -> 1.3569 ns/instruction (+39.0%), compilation +95.3%,
and total generated bytes 5,284 -> 19,748, including cold bodies. It does **not**
pass a blanket 3% per-microbenchmark regression gate. This is correctness work
with measured cost, not a claim that every pre-existing instruction became faster.

Final artifact, three alternating JIT/interpreter rounds:

| New path | JIT ns / guest instruction | Interpreter / JIT |
| --- | ---: | ---: |
| `general_carry` | 3.4427 | 5.0x |
| `general_cmeq` | 0.3889 | 251.4x |
| `general_ld1r` | 0.5050 | 86.3x |
| `general_literal` | 0.4885 | 40.2x |
| `general_rev32` | 0.3374 | 219.3x |
| `general_scalar_fcvt` | 3.6252 | 7.5x |
| `general_umaxp` | 0.6482 | 201.1x |

Five alternating rounds of eight compiler-generated general workloads all
produce correct checksums. Steady-state changes range from
-0.33% to +0.34% and
pass the 3% general-workload gate. First-call changes range from
-2.23% to +0.15%.
This does not remove the dedicated W-from-S tradeoff above.

These are isolated CPU kernels. They do not substitute for post-deployment
application testing. There is no measured Genshin/TFT frame-rate or loading-time
claim for this batch, and it does not repair the separately tracked Instagram
startup failures.

## Artifact and reproduction

The deployment replaced only the system-overlay library and restarted Waydroid.
At 18:06 CST, Android reported `sys.boot_completed=1`; mounted SHA-256, ELF build
ID, and zygote/system_server mappings match the new library. The host boot ID
did not change and the Android crash buffer was empty at that check. IR,
persistent caching and prewarming remain enabled; the runtime fallback-monitor
property was re-enabled after the container restart.

Post-deployment validation repeated the 1,202 ordinary cases and separately
passed cross-exec reuse with changed guest/host addresses and zero compilation
queued in the child. A guest fixture using the installed library and live
monitor property recorded 10,000 FRINTX fallback attempts in a v2 profile, with
the new build ID and zero evidence drops. Application performance remains to be
tested.

The previous library (`59e876bd...`) is preserved at
`/var/lib/waydroid/deploy-backups/20260924-180434-fallback-coverage2-fpflags/libberberis_arm64.so`.
Deployment commands, checks and initial monitoring export are under
`logs/jit-fallback-coverage2-20260924/deploy/` in the local workspace.
The completed `initial-records-compressed/current-build/` baseline contains 24
current-build process profiles from 13 packages, with zero evidence drops.
Deliberately skipped cold/companion observations remain separate from drops.
The earlier uncompressed export was interrupted and is not the baseline.

Final library SHA-256:
`4ce4b5c36a4cffe79dddfeb157cc106d2130e634a8bde16b1c6c59f260dadc3c`.
ELF build ID: `e161b81eb5946bbb21031fc833e6d0e6`.

Workspace artifacts and exact build/test/performance commands:
`logs/jit-fallback-coverage2-20260924/`.
The `before/` directory preserves the pre-task sources and deployed binaries;
`final-candidate/` holds the validated candidate. `source-change-manifest.json`
and `this-turn-source.patch` distinguish this work from pre-existing local edits.

Build from the Android tree using `m -j8 libberberis_arm64
berberis_runtime_arm64_loongarch64_tests
berberis_runtime_arm64_loongarch64_microbench`. Follow `DEVICE.md`, then use
`scripts/run-berberis-persistent-cache.py --binary PATH --output NEW_DIRECTORY`
for isolated correctness/cross-exec validation. This runner does not deploy the
library. General workload comparison uses `scripts/run-berberis-workloads.py`
with explicit baseline and candidate paths.
