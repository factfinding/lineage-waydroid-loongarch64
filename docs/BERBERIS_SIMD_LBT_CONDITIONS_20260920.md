# SIMD fallback removal and adjacent LBT conditions

Date: 2026-09-20. Candidate library and complete images built and validated;
these changes are now **included in the deployed `83f57f2e…` memory/CFG library**,
with integer IR enabled. Full images are built but not deployed. See
[deployment verification](BERBERIS_MEMORY_CFG_20260920.md#library-deployment).
Both changes are generic instruction lowering, with no application selection.

## Implementation

- Vector USRA now lowers to LSX shift/add for 8B/16B, 4H/8H, 2S/4S and 2D.
  It supports every legal immediate, including a full-lane-width shift that
  contributes zero. The accumulator and source are preserved through aliases;
  Q=0 clears the upper half before updating ThreadState and any SIMD cache.
- UADDLV supports all legal vector forms, including the former 8B lowering.
  Unsigned horizontal widening adds replace scalar byte loads and handle the
  newly translated H/S forms. Inactive source lanes are cleared before reduction,
  and the scalar result clears every unused destination bit before write-through.
- SIMD cache usage records the actual accumulator/source operands. Immediate
  bits do not become phantom register reads; all destination updates use StoreV.
- Adjacent arithmetic-to-condition sequences can use SETARMJ in mapped regions
  whose existing usage analysis records internal branch targets. This removes
  a flags reload and software bit extraction while retaining the architectural
  NZCV store. Unmapped regions keep the existing condition path.
- Subtraction hardware C remains borrow: CS/CC invert the condition, while HI
  explicitly combines `!borrow && !Z` and LS inverts that result. Other tested
  conditions use unchanged N/Z/V semantics. No hardware flag normalization is
  deferred into an unrelated instruction.
- Facts expire after the next guest instruction, at internal branch entries,
  and after CCMP/CCMN's hardware/software merge. Intervening memory, helpers,
  IR instructions and all other operations cannot carry a fact onward. A
  condition at region entry starts with no hardware-flag assumption.
- Existing HWCAP checks gate LBT. `BERBERIS_LBT=0` / `berberis.lbt=0` also disables
  reuse at process initialization. Tests can set `enable_lbt_conditions=false`;
  the microbenchmark adds `--no-lbt-conditions` for a condition-only comparison.

Guest registers and flags remain write-through. Register reservations, guest
signal recovery, memory ordering and callback ABI are unchanged. This slice
does not implement FCVTZU X-from-S, scalar USRA, ARMMOVE selection, ADC/SBC,
memory IR, persistent code caching or AOT.

## Correctness and instruction identity

- **267/267** device tests and **24/24** host assembler tests pass.
- **724** guest encodings are independently checked using LLVM, covering every
  new vector width/shift and alias fixtures. Ten host fixtures cover the added
  LSX/LBT methods. Shift oracles use widened lane arithmetic; reduction oracles
  sum lanes independently before comparison with both interpreter and JIT.
- Repeated source/destination sequences exercise actual SIMD caching, all
  destination vector bits, guest GPR preservation and architectural flags.
- LBT checks include both widths, add/sub, all 16 conditions, four conditional
  select forms, branches, conditional comparisons, ADC consumers, IR/mapping
  on/off, opt-out, entry edges and conditional merges. Emission checks prove
  SETARMJ is present only on the eligible path.
- A native asynchronous signal test runs ten million compare/select iterations
  while a signal handler deliberately overwrites LBT flags; the kernel restores
  the interrupted state and the result remains correct. An actual guard-page
  fault after arithmetic plus selection preserves committed guest flags and
  registers. Existing pending-signal/backedge tests remain enabled.

Independent assembler encodings and arithmetic oracles supplement interpreter
comparison; this is not validation on an independent ARM64 CPU.

## Performance against the deployed library

The table uses a fixed **15 alternating pairs** per workload, CPU 0, 1,100 warm-up
calls and 2,000 measured calls, with IR on and profiling/hot journaling off. Each
family passes its own 3% steady-state regression gate. Negative values mean
less elapsed time. Positive changes are retained rather than called speedups.

| Workload | Steady elapsed time | First invocation |
| --- | ---: | ---: |
| Decimal parsing | -8.76% | -0.97% |
| Byte hashing | +1.37% | -0.80% |
| RLE expansion | -2.50% | -0.05% |
| Pointer traversal | +2.92% | -1.10% |
| SIMD mix | -86.81% | -5.07% |
| Floating-point dot product | -0.14% | +0.39% |
| Indirect calls | -6.74% | -0.00% |
| Atomic update | -3.15% | +0.83% |

These compiler-generated kernels do not establish application startup, loading
or frame-rate gains. The unchanged FCVTZU conversion remains a measured float
workload fallback, outside this implementation slice.

The separate SIMD-only five-pair matrix passes all eight gates, with vector-mix
elapsed time reduced by 86.63%. Private profiling confirms that the old library
repeatedly falls back at USRA `0x6f211420` and UADDLV `0x6eb03800`; the candidate
has neither fallback and returns the independent reference checksum.

### Hash regression investigation

The initial combined five-pair run failed the hash gate at
**+6.49%**. It is retained in
`workloads-final/` and was not accepted. Hash timings included two ranges around
14 and 15 ms; the initial candidate had more of the slower observations. Both
versions showed the same translated region boundaries, and the hash loop has
intervening instructions between CMP and B.NE, so adjacent LBT reuse cannot apply.

The follow-up was fixed at 15 complete pairs across all eight workloads before
execution; its hash result is **+1.37%**. An additional 15-pair control
links the old and new emitters in one process, verifies generated-code identity
and compares the full 2,048-byte hash loop using the same native harness. Its
elapsed-time change is **-0.25%**. This distinguishes
an unchanged generated loop from the noisier separate-process timing; it does
not prove a specific microarchitectural cause or erase the initial failure.
Both matrices and the control are preserved for review.

## LBT condition-only comparison

All **34/34** paired microbenchmark execution gates pass. Five alternating
off/on pairs share one native process; arithmetic LBT stays on for both.
The adjacent compare/branch case reduces execution time by
**10.37%**, compilation time by
**6.58%**, and generated code shrinks from
**1976 to 1464 bytes**.
The largest positive compile-batch change among the controls is 1.79%.
Cases with no adjacent producer keep their existing generated condition code.

## Artifacts and reproduction

```text
libberberis_arm64.so  3974f32078da721a2de578a8dd09e18469e28fbd8dfbfb40c145eb0f4ad2de7d
system.img  ad2cfe61c8c5b36663467687162ff10c26f5f1a37687dfcd43699ee7763178b5
vendor.img  6736e5546a4fc317757e6d542ebd75298f9f25c939f0c435eadefbda88ecddfe
```

Build from the Android tree after envsetup/lunch, with at most eight jobs:

```sh
m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests berberis_runtime_arm64_loongarch64_microbench berberis_host_tests systemimage vendorimage
```

Then run `scripts/run-berberis-microbench.sh --skip-build`. Its build-enabled
wrapper currently encounters an unrelated unset-TOP error in envsetup under
`set -u`; the explicit product build above succeeds. EROFS extraction verifies
the system image's embedded library hash. The vendor image is an ext filesystem
and passes read-only `e2fsck -fn`; the initial EROFS format-probe rejection is
retained separately.

Evidence: `logs/jit-simd-lbt-20260920/`, including `baseline-source/`,
`baseline-bin/`, `source-delta.patch`, `source-sha256.json`, `audit-encodings.py`,
`host-ops.encoding`, `final-run/`, `assembler-tests.log`, `workloads-simd/`,
`workloads-final/`, `workloads-confirmation/`, `paired-final/`,
`hash-identity-control/`, `runtime-diagnostics.json` and the image checks.
The source delta is relative to the previous validated working tree, preserving
older uncommitted work; HEAD alone does not identify either candidate.

At the end of the pre-deployment implementation tests, the host boot ID remained
`5fe1fb17-c963-4dc9-b8c6-620d61fd3c84` on the 4 KiB kernel. Android
was running, global profiling/journaling were off and the crash buffer was empty.
CPU-heavy Angry Birds and Bilibili were stopped for comparison. No production
library/image deployment, application-data clearing or Waydroid restart was
performed during those tests. The subsequent combined-library deployment is
recorded in the link above.
