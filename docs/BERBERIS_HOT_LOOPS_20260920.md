# Common Lite hot-loop lowering

Date: 2026-09-20. Implementation, correctness/performance gates and complete
image build finished. **These changes are now deployed as part of the subsequent
`16d35692…` LBT library**; see [deployment verification](BERBERIS_LBT_FLAGS_20260920.md#deployment-verification-and-rollback).
The standalone `ee65abd9…` candidate documented below was not installed separately.
There is no package selection or new runtime
switch. The emitter changes apply with integer IR and register mapping
independently enabled or disabled.

## Changes

- Register ADD and logical NZCV use unsigned comparisons and bit insertion.
  Addition overflow uses `ANDN`, eliminating complement materialization.
  SUB retains short carry/zero branches after measured regressions, but forms
  N directly to remove redundant initialization. All flags remain committed.
- Flag-setting ADD/SUB-immediate consume cached sources directly and use the
  encoding's nonnegative immediate (at most `0xfff << 12`) to simplify overflow.
  For nonzero immediate, addition carry and subtraction no-borrow can both use
  `result < lhs`. Zero-immediate ADD and SUB have distinct carry handling.
  Low-word arithmetic consumes the raw W source before its independent
  normalization for flags; both old operand and result are normalized before
  flag calculations. This preserves low-word semantics without extending the
  result dependency chain. SP sources and ZR destinations keep their roles.
- Integer and S/D/Q register-offset accesses consume cached base/index sources
  directly. `ALSL.D` combines the legal 1–4-bit index shift and base addition.
  UXTW/SXTW extend into scratch registers. TBI follows the full address addition;
  cached pointers keep their tags. Q accesses still have two faultable halves.
- MADD/MSUB consume cached operands directly. MUL, the MADD zero-accumulator
  alias, omits the zero move/add; zero-accumulator MSUB still negates the product.

Guest decoding, IR coverage and cache-selection policy are unchanged. Register
and flag writes remain write-through. There is no lazy/deferred state, new signal
recovery convention, register reservation or callback ABI. Memory access order
and recovery points are preserved.

## Correctness

The device suite passes **258/258**. Five new tests cover independent 32/64-bit
NZCV arithmetic, randomized inputs, immediate zero/maximum/shifted forms,
SP/ZR roles, multiply aliases, cached/uncached indexed memory, negative and
dirty-high-bit offsets, tagged pointers, and an actual guard-page fault after
a flag-setting instruction. The fault preserves committed flags and old cached
sources, and reports the faulting guest PC. Existing signal/backedge, floating
point, SIMD, JNI and syscall tests remain enabled.

The LoongArch assembler suite passes **21/21**. New host encodings were checked
against LLVM assembly; **127 ARM64 fixtures** were checked with NDK Clang.
A separate **360,448-case** arithmetic sweep covers every legal immediate/shift
encoding in both widths and checks carry/overflow shortcuts against widened
arithmetic. Runtime expectations use original operands and widened sums, not
the translator's result/lhs shortcut or shared IR helpers. The first address
test incorrectly expected one Q recovery point; inspection confirmed two
unchanged 64-bit halves. Its expectation was corrected before performance
acceptance, and the failed initial log is retained.

## General workload measurements

The baseline is the deployed `5cc76b4e…` library, saved before editing. Eight
Clang `-O2` ARM64 workload families use isolated old/new shared libraries;
independent native/Python references check every result. Five alternating pairs
use CPU 0, 1,100 warm-up calls and 2,000 timed calls, IR on, profiling and hot
journaling off. Negative changes mean lower elapsed time. Each family has its
own 3% steady-state regression gate; gains cannot waive another family's failure.

| Workload | Steady elapsed time | First invocation |
| --- | ---: | ---: |
| Decimal parsing | -16.82% | -0.64% |
| Byte hashing | -19.58% | +0.50% |
| RLE expansion | -12.05% | +0.48% |
| Pointer traversal | -11.22% | +0.14% |
| SIMD mix | -0.04% | +0.69% |
| Floating-point dot product | -5.67% | +0.02% |
| Indirect calls | -8.02% | -0.12% |
| Atomic update | -0.07% | +0.06% |

All eight gates pass. Six independent families improve; SIMD and atomics are
effectively unchanged. First invocation is effectively unchanged in this run.
These are compiler-generated workload measurements, not application startup,
game-loading or frame-rate measurements. They support broader execution gains
without establishing faster startup for most apps.

## Paired microbenchmarks

All **34/34** execution controls are validated against the 3% gate. The initial
five-round matrix passes 33 cases; the unchanged bitwise-identity case needs
the address-layout-controlled check below. Old/new emitters share one executable. Each case uses
10 million execution iterations; compile batches use 500 fresh translations.
Checksums match in every pair. Five unchanged controls compare emitted code
byte-for-byte with the baseline. The bitwise-identity code is identical (412
bytes), but separate processes produced two timing modes and an apparent +9.28%
median regression. Ten alternating pairs within a single process keep the native
stack/code layout common and give +0.15%; all five unchanged controls are within
0.16%. The initial failed result is retained in `ab-accepted/`, and its resolution
is recorded in `paired-control/` and `gate-summary.json`. This is a controlled
measurement refinement, not a change to the optimized code or a waived gate.

| Control | Execution time | Compile time | Generated bytes, old → new |
| --- | ---: | ---: | ---: |
| Repeated register CMP + B.GE | -4.54% | -1.69% | 3128 → 2872 |
| Byte-hash loop | -16.47% | -0.97% | 368 → 320 |
| Flag-setting/BFM analysis mix | -7.96% | -13.05% | 4268 → 3500 |
| Existing cached GPR | +0.08% | -0.83% | 544 → 544 |
| Existing cached SIMD | -0.21% | -3.15% | 1056 → 1056 |
| Live register/shift IR | +0.07% | -0.50% | 1576 → 1576 |

Compile-batch median changes range from -13.05% to
+0.67% across reporting controls. SP region-chain cases do
not report compile batches. No measured compile slowdown exceeds 3% in this run.

## Regressions found and resolved

Flags-only ablation regressed parsing and hashing by about 4%, while indexed
addresses helped traversal/dot product and multiply lowering helped parsing/hash.
These three-round ablation numbers are not additive or final acceptance evidence.

The first immediate-specialized version passed all eight workload gates but
regressed repeated register CMP + B.GE by 6.98%. Register SUB therefore retains
its short carry/zero branches. Subsequent five-round workload testing caught
pointer traversal regressions of 5.58% and 6.44%. Live perf-map and generated-code
capture showed the 32-bit counter's input extension placed before arithmetic.
Restoring short immediate-SUB branches improved other families but did not fix
traversal; moving W-source normalization after arithmetic removed that dependency
and changed traversal to an improvement of about 11.2%. This is a general
instruction-scheduling change, with no application/workload detection or padding
chosen to fit one benchmark. Full correctness and both final performance matrices
were rerun. Earlier failed gates remain in the evidence directory.

## Artifacts and device state

The library, tests, microbenchmark and complete system/vendor images build with
at most eight jobs. Full EROFS extraction verifies the embedded system library
against the tested shared-library hash:

```text
libberberis_arm64.so  ee65abd9248bcc11d9c80bfac2eeb6b5ec056dce88bbd679048a49be265ac852
system.img  5349dc1d1de93ecd1b86a2a1b11c25241aed83f39cbfecb81b0932c1c115fc33
vendor.img  6736e5546a4fc317757e6d542ebd75298f9f25c939f0c435eadefbda88ecddfe
```

At completion of this standalone candidate's tests, the device overlay remained
`5cc76b4e…`, IR stayed on, global profiling/journaling stayed off, and Android data
was unchanged. Diagnostic profiling was confined to private benchmark processes.
Its final device-state evidence records that pre-deployment state. The later LBT
deployment now includes these changes, as linked above.

## Evidence and reproduction

Local evidence is under `logs/jit-hotloops-20260920/`:

- `baseline-source/`, `baseline-bin/`, `initial.diff`, `initial-head.txt`: exact
  starting state, including earlier uncommitted work. HEAD alone is incomplete.
- `host-ops.*`, `audit-guest-fixtures.py`, `guest-fixtures*`,
  `verify-immediate-arithmetic.py`: independent encodings and arithmetic.
- `word-schedule/correctness.log`, `assembler-final.log`: final correctness.
- `workloads-word-schedule/`: final eight-family shared-library comparison.
- `ab-accepted/`, `run-ab-accepted.py`: initial final-source 34-case matrix.
- `paired-control/`, `build-paired-control.py`, `run-paired-controls.py`,
  `gate-summary.json`: emitted-code identity and ten in-process pairs resolving
  the unchanged control's bimodal timing.
- `build-ab-control.py`: two emitters in one binary; the unchanged IR headers
  are shared. `--reference-backend` selects the baseline and `--verify-backends`
  checks code identity on unchanged controls.
- `build-ablation-libraries.py`, `workloads-{flags,address,multiply}/`: isolated
  exploratory versions, built without replacing the installed library.
- `workloads-first/`, `workloads-immediate/`, `ab-first/`, `ab-final/`,
  `workloads-final/`, `workloads-sub-branches/`: earlier candidate results,
  including failed gates. Directory names do not imply final acceptance.
- `capture-pointer.py`, `pointer-{baseline,candidate}-*`: live pre-fix code,
  perf maps and disassembly used to inspect the dependent traversal loop.
- `build-word-schedule.log`, `build-images-accepted.log`, `artifact-sha256.json`,
  `image-verification.json`: final builds, hashes and embedded-library check.
- `source-delta.patch`, `source-sha256.json`, `device-final-state.json`: exact
  round delta and final device state.

Build from the Android tree after envsetup/lunch, using at most eight jobs:

```sh
m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests \
    berberis_runtime_arm64_loongarch64_microbench systemimage vendorimage
```

`scripts/run-berberis-microbench.sh` runs full correctness before standard timing.
`scripts/run-berberis-workloads.py` stages isolated libraries and records hashes,
boot ID, independent checksums and per-family performance gates.
