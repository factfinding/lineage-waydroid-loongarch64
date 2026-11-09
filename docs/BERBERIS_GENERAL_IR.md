# General workloads and mixed-region integer IR

Date: 2026-09-19. Status: implementation, device validation and paired image
build complete; **the library is deployed and IR remains enabled**. It replaces
the [first IR foundation](BERBERIS_JIT_FOUNDATION.md) library on the local device.
The newly built full images have not been deployed.

This round removes redundant analysis for the existing integer IR subset and
allows it to optimize eligible sequences inside mixed Lite regions. Selection
depends on instruction semantics and region structure, with no application
names or game-specific policy. Eight compiler-generated ARM64 workloads provide
an initial general regression matrix. These results do not establish a benefit
for most Android applications or quantify game loading.

## Implementation and boundaries

Source paths are relative to `frameworks/libs/binary_translation/`:

- `lite_translator/arm64_to_loongarch64/lite_translate_region.cc` derives exact
  GPR reads and writes directly from IR. Constants have no source reads; MOVK
  reads its destination; ADD/SUB-immediate observes SP semantics. ZR never
  enters the register-usage table. Source-aware selection, ordered effects and
  loop initial-load hoisting retain the existing contracts.
- `lite_translator/include/berberis/lite_translator/arm64_integer_ir.h` adds a
  Lite barrier and operates on individual contiguous IR spans. Supported
  operations remain MOVN/MOVZ/MOVK and non-flag-setting ADD/SUB-immediate.
  This round adds no ARM64 encoding family or independent branch decoder.
- For mixed regions, the original Lite translator discovers actual backward
  targets and records legacy register effects. Supported IR instructions need
  labels and effect metadata but do not emit throwaway analysis code. Folding
  stops at every Lite instruction and internal entry; emitter temporary facts
  reset at these boundaries. Early returns truncate the analysis plan.
- A shared-decoder preflight avoids allocating a mixed plan for regions with
  no qualifying span. Mixed spans need at least two instructions and a W-width
  operation or MOVK. The previously rejected all-X simple subset stays on Lite.
  Branch discovery can further split or reject a preflight candidate.
- `LiteTranslateParams::use_direct_integer_ir_analysis=false` retains the
  emitted analyzer for differential validation. It is a test parameter, not a
  new persistent device setting. Compile statistics add `ir_spans` and
  `direct_analysis_insns`; existing profiling defaults remain unchanged.

Every architectural update still writes through to `ThreadState`. Memory
lowering, recovery entries, backedge signal checks, helper transitions and
register reservations remain on their existing paths. There is no motion
across memory/branch barriers, deferred writeback, SSA allocator, background
compiler, persistent executable cache or AOT in this round. Runtime IR remains
opt-in and limited to mapped hot upgrades; the cold tier retains Lite.

## Correctness and build validation

The final Soong-built device suite passes **246/246** tests, including 13 IR
tests. Seven new tests cover mixed memory/SIMD/scratch boundaries, alternate
backedge entries, pending-signal exits, forward exits, recovery metadata,
random mixed arithmetic/memory regions and early returns. Existing randomized
pure IR and new mixed cases combine interpreter comparison with independent
arithmetic/memory expectations. Mapped test regions also require byte-identical
generated code between direct and emitted usage analysis.

The backedge fixtures include B.cond, CBNZ, TBZ and unconditional B, with an
independent NDK assembler check of the fixtures. These tests supplement the
earlier shared-decoder encoding validation; agreement between two consumers of
the same decoder is not treated as an independent opcode oracle.

The evidence-only A/B candidate object passes all 13 IR tests separately. All
23 existing microbenchmark controls produce byte-identical code with old/new
backends in one executable. The standard microbenchmark script also completes
the full suite, 23 scenarios and their `perf stat` captures.

Build command, from the active Android tree, after envsetup and lunch:

```bash
m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests \
    berberis_runtime_arm64_loongarch64_microbench systemimage vendorimage
```

The final paired image build passes. EROFS extraction verifies that the system
image contains the same candidate library as the tested build output.

| Artifact | SHA-256 |
| --- | --- |
| Candidate library | `55e16bafd019d2974950fb7e483be40dc9a405262543e21adabdd12a07bbfe9c` |
| `system.img` | `ee49e88bfb4c209d3e51616cb2248fbcc88b2ec6ec87e6e588d8eb4fce497d0a` |
| `vendor.img` | `7e9894f7095937cdc941cc8eed0ade352f79a6b8f9fbba9b915dee0349d0f668` |
| Runtime tests | `d9bfd9f8bb6082dffb66922cc21e260ea12680d55095c3c7a52306bbda905864` |
| Microbenchmark | `2927859aa344c6872d12201a75d825e98ec6473e4a719176580c0b8ab3dce521` |

## Paired microbenchmarks

Reference: the previously deployed foundation source snapshot, library hash
`594d6e0d57243bd531022e3f3ffa52111e226c976c15d12bafc2a3e119f8cd8e`.
Its source was saved before this round; repository HEAD alone is not that
snapshot because the foundation changes were still uncommitted.

Old and new backends share one timing executable, avoiding separate harness
layout differences. Five alternating rounds use CPU 0, 10 million execution
iterations and 500 fresh, uninstalled translations per compile batch. IR is
enabled for both. Compile timings include instrumented stages and allocation,
not code installation. Values below are changes in medians; negative is less
time. Both the translation cost and execution benefit matter.

| Case | Execution time | Compile time | Compile microseconds, old → new | Generated bytes, old → new |
| --- | ---: | ---: | ---: | ---: |
| Pure constants | +0.63% | -30.78% | 10.56 → 7.31 | 920 → 920 |
| Pure live inputs | +1.56% | -28.44% | 10.86 → 7.77 | 860 → 860 |
| Mixed memory | -17.19% | +11.47% | 17.46 → 19.46 | 2012 → 1884 |
| Mixed SIMD | -4.24% | -5.27% | 13.01 → 12.32 | 1128 → 672 |
| Mixed branches | -8.71% | -1.64% | 16.02 → 15.76 | 1012 → 564 |
| Mixed scratch clobbers | -2.30% | +11.74% | 15.05 → 16.82 | 1436 → 1180 |

The two pure cases isolate faster compilation rather than new execution
optimizations. Their direct register-analysis stage costs 1.61/2.20 µs versus
5.87/6.62 µs with the emitted reference analyzer in the same candidate.
All 23 existing execution controls stay within the 3% slowdown gate; their
unchanged generated bytes mean observed small timing gains are not evidence of
new code-generation benefits. The preflight still adds work: compile-time
changes for these controls range from -1.64% to +11.67%. This is not a claim
that all translation is cheaper. The mixed memory/scratch cases likewise trade
additional hot-compilation work for better executed code.

## Compiler-generated ARM64 workloads

Sources and reproduction instructions are in
[`tests/berberis-workloads/README.md`](../tests/berberis-workloads/README.md),
with runner [`scripts/run-berberis-workloads.py`](../scripts/run-berberis-workloads.py).
Each workload is checked against an independent Python result model and native
reference, then run through two isolated Native Bridge libraries. Linker
dependency listings verify library selection. No installed library is replaced.

Five alternating fresh-process pairs per workload use CPU 0, IR on, the existing
4/1000 cold/hot thresholds and 64-instruction regions. After 1,100 warm-up calls,
each timed batch makes 2,000 calls. The final run exits successfully with no
case exceeding the 3% sustained slowdown gate; all checksums match.

| Workload | Sustained elapsed time | First kernel call |
| --- | ---: | ---: |
| Decimal parsing | -6.97% | +6.93% |
| Byte hashing | -0.01% | +5.66% |
| RLE expansion | -0.49% | -2.79% |
| Pointer chasing | +0.01% | -0.42% |
| Integer vector processing | -0.22% | -0.70% |
| Strict floating-point dot product | -0.21% | +6.44% |
| Indirect calls | -1.67% | -1.42% |
| Single-thread atomic updates | +0.24% | -1.91% |

Parsing shows the clearest sustained benefit; most other cases are effectively
unchanged. First-call times include cold translation, but exclude process
startup, library loading and data preparation. They range roughly 132–342 µs
in the reference and show mixed changes. These five samples do not establish a
cold-start improvement or tail-latency result. Per-case median peak process RSS
changes range from -284 to +124 KiB around 106 MiB; RSS includes shared libraries
and is not a generated-code pool measurement. Cumulative process CPU includes
initialization and warm-up and is recorded without relabeling it compiler CPU.

The matrix covers deterministic native kernels, not full applications, general
codecs, allocators, JNI or concurrent synchronization. Further instruction
coverage and application measurements are needed before claiming broad gains.

## Evidence and device state

Local evidence is under `logs/jit-general-20260919/` in the workspace:

- `baseline-source/`, `baseline-bin/`, `initial.diff`: preserved starting state.
- `ab-idle/`: accepted five-round A/B raw runs and summary;
  `code-identity-final.jsonl`, `ab-candidate-ir-tests.log`: controls.
- `workloads-final/`: accepted eight-family comparison, hashes, linker listings,
  checksums, CPU/RSS and timing ranges.
- `final-device/`: 246-test suite, all microbenchmarks and `perf stat` data.
- `final-build-prefilter.log`, `SHA256SUMS`, `image-check.log`: build and artifacts.
- `final-device-state.txt`, `final-crash.log`: final state and empty crash buffer.

Pilot and earlier A/B runs remain available but are not acceptance results.
Background applications interfered with an earlier run; `ab-prefilter/` is
explicitly marked interrupted. The user authorized stopping 金铲铲之战,
`com.rovio.baba` and `com.xingin.xhs` before the final idle comparisons.
The evidence-only old backend uses `-Wno-switch` because the shared header now
adds a Lite barrier enum value that the old implementation cannot receive;
production builds retain their normal warnings policy.

Before deployment, the host stayed on 4 KiB pages with boot ID
`8f1ca1a8-eacb-4ebb-b2e5-deb720aeaf9f`; the isolated comparisons retained the
foundation library and made no persistent-property changes.

## Deployment and rollback

The user subsequently authorized deployment. The library was installed through
the writable system overlay, and the container and `noctis` graphical session
were restarted. Android reaches `sys.boot_completed=1`; the effective
`/system/lib64/libberberis_arm64.so` matches
`55e16bafd019d2974950fb7e483be40dc9a405262543e21adabdd12a07bbfe9c`.
The post-deployment suite passes **246/246** again. The session and container
are running, the crash buffer is empty, and the host boot ID is unchanged.

All eight ARM64 workload checksums pass through the installed dynamically linked
`berberis_program_runner_arm64`, with no library-path or IR environment override.
The existing device property enables IR. Six workloads record tier-2 IR spans
and direct usage analysis; the vector and floating-point probes record no IR,
consistent with this restricted integer subset. The decimal-parsing control
with `BERBERIS_INTEGER_IR=0` returns the same checksum and records zero IR spans
and direct-analysis instructions. Diagnostic profiling and a hot threshold of
16 apply only to these short-lived probes; these runs verify deployment and
are not additional performance measurements.

Persistent `berberis.integer_ir=1` and both startup configuration files are
unchanged. Global profiling and hot journaling remain disabled. Full images
and Android application data were not replaced or cleared.

Evidence is in `logs/jit-general-20260919/deploy-20260919-224020/`, including
`deploy.py`, `verify.py`, `verification-summary.json`, `correctness.log`,
per-process compile logs, and `runtime-smoke-summary.json`. The old library and
configuration snapshot are backed up at:

```text
/var/lib/waydroid/deploy-backups/20260919-224020-jit-general-ir/
```

To roll back this deployment, stop the `noctis` session and container service,
restore `libberberis_arm64.so` from that exact directory to
`/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so`, retaining
root ownership and mode 0644, then restart the container and user session.
Verify the old hash
`594d6e0d57243bd531022e3f3ffa52111e226c976c15d12bafc2a3e119f8cd8e`.
Configuration restoration is unnecessary for this library-only rollback;
the previous foundation also used the same persistent IR setting.
