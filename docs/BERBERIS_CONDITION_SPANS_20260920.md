# LBT flag spans and cost-gated conditional selection

Date: 2026-09-20. Implemented and validated; now **included in the deployed
`83f57f2e…` memory/CFG library**. Full images are built but not deployed. See
[deployment verification](BERBERIS_MEMORY_CFG_20260920.md#library-deployment).
Comparison baseline for the implementation measurements below is the prior
SIMD/adjacent-condition candidate
`3974f32078da721a2de578a8dd09e18469e28fbd8dfbfb40c145eb0f4ad2de7d`.
Neither comparison library was installed separately. These changes do not
select applications by package name.

## Implementation

LBT hardware flags now survive explicitly audited, non-flag-setting wide moves,
ADD/SUB immediate and shifted-register operations, logical shifted-register
operations, bitfields, ordinary multiply/add/subtract, conditional selects,
NOP and the current pure integer IR subset. The audit concerns both architectural
NZCV and host LBT state: an ARM instruction merely preserving NZCV is not enough
if its lowering calls a helper or clobbers hardware flags.

Each instruction expires the fact by default. Only audited lowerings propagate
it. Internal branch entries clear it; memory, other control flow and unaudited
instructions stop propagation. CCMP/CCMN explicitly clear the fact after their
hardware/software merge. Existing HWCAP and mapped-region entry metadata gates
remain required. Subtraction retains its borrow convention until each audited
consumer applies the architectural condition mapping. Architectural flags,
GPRs, vectors and SP remain write-through.

Conditional selection is deliberately cost-gated on this LA664 device:

- AL/NV and plain same-source CSEL become unconditional moves.
- Nonzero same-source CINC/CINV/CNEG become short arithmetic chains.
- A zero/zero CSNEG always produces zero.
- One-zero-source CSEL and zero/zero CSET/CSETM use branchless lowering only
  when valid LBT flags are available. Software-condition versions keep their
  original branches. Avoiding the software flag dependency on the selected value
  is the code-level rationale; the measurements establish the regression,
  not a complete microarchitectural attribution.
- General two-source conditional selection retains the existing branch path.
- All paths preserve W zero-extension, zero-register semantics, operand aliases,
  destination write-through and the mapped-tier register reservations.

The added MASKEQZ/MASKNEZ encodings are independently checked with LLVM and
follow [Loongson's official instruction semantics](https://loongson.github.io/LoongArch-Documentation/LoongArch-Vol1-EN.html).
This slice adds neither memory IR, multi-block forward linking, deferred state
writeback nor persistent JIT caching/AOT.

## Rejected experiments

The initial unrestricted two-source mask lowering helped random conditions but
regressed predictable conditions. Its first run had Angry Birds consuming about
3.3 CPU cores; that run is retained in `targeted-first/`. After stopping the
previously authorized application, the original lowering still regressed the
predictable case by 14.35%. A shorter NOR variant regressed it by 16.38%, despite
improving the unpredictable case by 40.40%. Neither lowering is the default.

The first selective variant also failed: software-flag zero-source choices
regressed the predictable case by 10.72%. Its complete 41-case matrix is retained
in `paired-selective-v1/` (also originally written to `paired-final/`). The final
policy leaves that generated code unchanged and only enables the hardware-flag
version after validating both predictable and unpredictable controls. No failed
run was silently replaced by a successful rerun of the same implementation.

## Correctness

- **270/270 device tests**, including all earlier translator/compatibility tests.
- **25/25 host assembler tests**.
- **1,024 conditional-select encodings** and 18 gap instructions independently
  assembled with LLVM, plus the new mask encodings and additional benchmark
  fixtures. The select tests use an independent ConditionHolds/value oracle as
  well as interpreter comparison, covering all 16 conditions, W/X widths,
  overlapping registers, discarded destinations, ZR and high-bit normalization.
- Emission assertions distinguish actual branch elimination/mask emission from
  simply passing the value tests on an unchanged fallback path.
- Hardware-flag alias tests cross LBT on/off, mapping on/off, each new option,
  add/sub, widths and conditions. Gap tests cover both preserving and stopping
  effects, IR on/off, internal entries and CCMP merges.
- The native signal test deliberately clobbers hardware LBT state while a
  ten-million-iteration guest loop uses flags across MOV/ADD. The guard-page
  fault case consumes flags after a pure gap and then faults, checking committed
  guest state and the exact fault PC.
- **40 isolated workload/configuration checks** pass with the two new runtime
  switches in all four combinations and an additional LBT-disabled control.

Independent assembler/value checks do not constitute execution on an independent
ARM64 CPU. Application startup/frame-rate effects remain unmeasured.

## Paired execution controls

All **43/43** controls pass the pre-existing 3% execution regression threshold.
There are nine alternating pairs in the same process, CPU 0, IR enabled,
3,000,000 measured iterations and 500 repeated compilations. The off side disables
both new optimizations while retaining the prior adjacent-condition LBT path.
Negative changes mean lower elapsed time. Selected results:

| Control | Execution time | Generated bytes, off → on |
| --- | ---: | ---: |
| `condition_select` | -7.96% | 2384 → 2256 |
| `hash_loop` | -11.00% | 304 → 292 |
| `select_predictable` | +0.44% | 2112 → 2112 |
| `select_unpredictable` | +0.30% | 2112 → 2112 |
| `select_alias_predictable` | +0.15% | 2080 → 2080 |
| `select_alias_unpredictable` | +0.24% | 2080 → 2080 |
| `select_alias_lbt_predictable` | -18.55% | 2052 → 1284 |
| `select_alias_lbt_unpredictable` | -43.28% | 2048 → 1280 |
| `select_same_predictable` | -11.39% | 2112 → 1600 |
| `select_same_unpredictable` | -50.75% | 2108 → 1596 |
| `lbt_flag_span` | -15.10% | 1540 → 1348 |

The largest positive compile-batch change among these controls is
0.45%; these timings compare switches in one compiler, rather than
proving compilation-speed improvement over the previous library.

## Compiler-generated workloads

Nine alternating library pairs per family, 1,100 warm-up calls, 2,000 measured
calls, CPU 0, IR on, profiling and hot journaling off. These use two private
libraries through LD_LIBRARY_PATH, not a system deployment. All eight independent
steady-state gates pass. Raw results include first invocation, CPU time and RSS.

| Workload | Steady execution time | First invocation |
| --- | ---: | ---: |
| `decimal_parse` | -0.27% | +1.77% |
| `hash_bytes` | +0.58% | +2.08% |
| `rle_expand` | +0.25% | +2.88% |
| `pointer_chase` | -4.58% | -1.23% |
| `vector_mix` | -0.12% | -1.54% |
| `float_dot` | -0.03% | -0.92% |
| `indirect_calls` | -0.15% | +3.62% |
| `atomic_update` | +0.25% | -2.90% |

These workloads use independent native/Python checksums. The result is not a
claim that every ARM64 application improves by the same percentage.
In particular, the small `hash_loop` control's 11% gain does not carry over to
the complete `hash_bytes` workload, which changes by +0.58%. Pointer traversal
is the clearest improvement in this matrix. First-invocation timings have no
3% acceptance gate here: indirect calls increase by 3.62%, while their steady
execution is essentially unchanged.

## Controls, build and artifacts

New process-initialization switches (default enabled):

- `BERBERIS_LBT_FLAG_SPANS=0` / `berberis.lbt_flag_spans=0` retains adjacent-only
  LBT reuse.
- `BERBERIS_BRANCHLESS_SELECT=0` / `berberis.branchless_select=0` retains original
  conditional-select lowering.
- Existing `BERBERIS_LBT=0` / `berberis.lbt=0` disables all hardware flag use;
  independent same-source/unconditional selection can still operate.

The test parameters and microbenchmark `--no-lbt-flag-spans` /
`--no-branchless-select` switches allow controlled comparisons without changing
persistent device properties.

Build after envsetup/lunch, at most eight jobs:

```sh
m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests berberis_runtime_arm64_loongarch64_microbench berberis_host_tests systemimage vendorimage
```

The standard microbenchmark script runs successfully with `--skip-build` after
that explicit build. The final test executable passes the complete 270-test
suite. The system EROFS image passes extraction and contains the exact library
below; the ext-format vendor image passes read-only `e2fsck -fn`.

```text
libberberis_arm64.so a6637217e0129ebcb9e06f3a2f374bfda40eeedda38d7bb0496aeb600bd5872d
system.img 99293e77ea6a7badd7dc6379d884ad5a8e1f3c61a9d45b4534615c8244c81014
vendor.img 6736e5546a4fc317757e6d542ebd75298f9f25c939f0c435eadefbda88ecddfe
```

Evidence lives in `logs/jit-condition-spans-20260920/`: initial working-tree and
binary snapshots, `source-delta.patch`, source/artifact hashes, independent
encodings, rejected experiment directories, `standard-run/`,
`correctness-final.log`, `paired-cost-gated/`, `workloads-final/`, runtime switch
checks, final device state and image checks. This source delta builds on older
uncommitted work; HEAD alone does not identify the candidate.

At the end of the pre-deployment implementation tests, host boot ID remained
`5fe1fb17-c963-4dc9-b8c6-620d61fd3c84` with 4 KiB pages. Android was running;
no production library/image was replaced, no data was cleared, and Waydroid was
not restarted during those tests. The crash buffer was empty. The subsequent
combined-library deployment is recorded in the link above.
