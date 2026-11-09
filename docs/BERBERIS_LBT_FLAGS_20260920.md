# LBT arithmetic flags in the LoongArch64 Lite JIT

Date: 2026-09-20. **Library deployed and verified** at 21:06 HKT. Complete images
are built and verified but have not been deployed.
This library includes the preceding common hot-loop changes and adds hardware
flag computation. Performance below is incremental over `ee65abd9…`, not over
the older `5cc76b4e…` library replaced during deployment.

## Implementation

- W-width flag-setting add/sub uses `armadd.w/armsub.w` with unconditional
  predicate AL. X-width uses `x86add.d/x86sub.d`. These compute flags only;
  normal LoongArch instructions still produce the numeric result.
- `armmfflag` exports NZCV using selector 0x39. `bstrpick.d` extracts bits 31:28
  without leaking the export's sign extension into the packed CPUState flags.
  Subtraction borrow is inverted to architectural ARM64 no-borrow C.
- Register/extended-register arithmetic, comparisons and executed CCMP/CCMN
  paths share the helpers. Nonzero ADD/SUB immediate uses the same LBT path;
  zero immediates keep their cheap specialized software flags.
- Every update still writes through to ThreadState at the existing instruction
  boundary. Conditions, ADC and exits read committed architectural flags.
  Hardware flags are temporary and are never assumed valid across guest
  instructions, branch merges, helpers or exits. There is no new persistent
  flag/register cache, signal recovery convention, guest decoder, IR policy,
  SIMD or floating-point change.
- ARM LBT HWCAP is required for W operations. The X path requires both x86 LBT
  arithmetic and ARM LBT flag export; unsupported paths retain software
  lowering. Kernel support is checked through HWCAP, not CPU model matching.
- Default enabled where supported. `BERBERIS_LBT=0` or Android property
  `berberis.lbt=0` disables it at translator/process initialization; changing
  a property does not rewrite already-generated code in an existing process.
  `LiteTranslateParams.enable_lbt=false` and microbenchmark `--no-lbt` provide
  explicit differential controls.

This is the first LBT implementation slice. Hardware condition/selection reuse,
LBT logical lowering, ADC/SBC lowering and SCR allocation remain future work.
The current logical software path is already small, while persistent flag reuse
requires separate carry-convention and control-flow validity tracking.

## Correctness and independent encodings

The final device suite passes **260/260**; the LoongArch assembler suite passes
**22/22**. Two new runtime cases verify feature-gated emission/disable and chains
of arithmetic, ADC, all conditional selects and conditional comparisons in both
widths, with register caching and IR independently on/off. Existing widened
arithmetic oracles, immediate edge/alias/SP/ZR checks and guard-page recovery now
run with LBT enabled and disabled. Existing signal polling tests remain enabled.
The test covers all guest GPRs, flags and exit PC after chained operations.

Nine new assembler fixtures were independently checked with LLVM; the eight
instructions of the chained ARM64 fixture were independently assembled by NDK
Clang. Earlier standalone LA664 probes verified 3,595,008 arithmetic/condition
checks and 770,560 additional C checks. These are device probes, not measurements
on an independent ARM64 CPU. The final JIT tests additionally use the existing
interpreter and widened-arithmetic references.

A final audit strengthened X-width feature gating because `armmfflag` itself
requires ARM LBT. Earlier results are retained in `first-run`, `paired-results`
and `workloads`; final-source correctness and both performance matrices were
rerun. The target supports both bits, so this does not change its emitted code.
An initial final-source timing run encountered background Chrome CPU load,
including large swings in unchanged controls. Its full results are retained in
`paired-final-noisy/`. Chrome was stopped and the full matrix rerun under idle
conditions; noisy results were not used for acceptance.

## Incremental general workload performance

Five alternating baseline/candidate pairs, CPU 0, 1,100 warm-up calls, 2,000
measured calls, IR enabled and profiling/hot journal disabled. Both libraries
run in isolated processes without installation. Native and Python references
check checksums. Each family independently passes the 3% steady-state regression
gate. Negative numbers mean lower elapsed time.

| Workload | Steady elapsed time | First invocation |
| --- | ---: | ---: |
| Decimal parsing | -12.42% | +0.90% |
| Byte hashing | -5.32% | -1.10% |
| RLE expansion | -7.55% | +1.44% |
| Pointer traversal | -3.82% | -1.71% |
| SIMD mix | +1.04% | -0.45% |
| Floating-point dot product | +0.27% | +0.12% |
| Indirect calls | -0.67% | +0.19% |
| Atomic update | +1.01% | +0.50% |

These are compiler-generated ARM64 kernels, not application startup or game
loading measurements. First-invocation differences do not establish startup
improvements across applications. Small positive changes remain visible above.

## Paired microbenchmarks

All **34/34** execution gates pass. Each benchmark runs five alternating LBT
off/on pairs in one process, using five million execution iterations and 500
fresh-translation iterations where supported. Both paths share the same native
harness and return matching checksums. The evidence-only paired harness adds
no production lowering changes. Negative numbers mean lower time.

| Benchmark | Execution | Compile batch | Generated bytes, off → on |
| --- | ---: | ---: | ---: |
| flag_conditionals | -21.38% | -11.83% | 2872 → 1976 |
| decoded_analysis_flags | -24.46% | -13.45% | 3500 → 2732 |
| hash_loop | -6.17% | -1.79% | 320 → 304 |
| gpr_cached | -0.08% | -0.39% | 544 → 544 |
| simd_cached | +0.08% | -0.05% | 1056 → 1056 |
| ir_register_live | -0.09% | +0.12% | 1576 → 1576 |

## Artifacts

```text
libberberis_arm64.so  16d35692332c8322edbabb687e660ca8b369b648983cb5f0dbc5da7126ba7334
system.img  24d336b33e50766d3e9513326cc634b39bb599d6d28bdf507550bd1e35985d35
vendor.img  6736e5546a4fc317757e6d542ebd75298f9f25c939f0c435eadefbda88ecddfe
```

EROFS integrity/extraction verifies the image's embedded library against the
tested candidate. The library is now installed through the writable system
overlay; complete images remain undeployed.

## Deployment verification and rollback

Waydroid was restarted on 2026-09-20 after backing up `5cc76b4e…` to
`/var/lib/waydroid/deploy-backups/20260920-210600-jit-lbt/libberberis_arm64.so`.
Android reached `sys.boot_completed=1`; both the container and the `noctis`
graphical session are running. The effective `/system/lib64/libberberis_arm64.so`
hash is `16d35692…`, and the new zygote maps the installed library.

- Post-deployment native correctness: **260/260** tests pass.
- All **eight** compiler-generated ARM64 workloads return their independent
  reference checksums through the system program runner and installed library,
  without an isolated `LD_LIBRARY_PATH` or LBT/IR override.
- A private `BERBERIS_LBT=0` parsing control returns the same checksum. Per-process
  diagnostic logs confirm hot translation and IR spans in applicable workloads;
  these checks do not measure application loading performance.
- `berberis.integer_ir=1` and `lite-translate-or-interpret` remain configured.
  `berberis.lbt` is unset, selecting the new default-enabled behavior. HWCAP is
  `0x1dfff` with both ARM and x86 LBT support; the zygote has no environment
  override disabling LBT. Global profiling and hot journaling remain off.
- The crash buffer is empty. Kernel `7.1.13-aosc-main-4k`, 4096-byte pages and
  host boot ID `5fe1fb17-c963-4dc9-b8c6-620d61fd3c84` are unchanged. Application
  data and persistent properties were retained.

For rollback, follow `DEVICE.md`'s library deployment procedure using the exact
backup above, then restart the user session. Verify the restored hash is
`5cc76b4ea7d5bc502fd232285c375382e17de991e13845ee8f4951faaa5a4ae0`.

## Reproduction and evidence

Local evidence is `logs/jit-lbt-20260920/`:

- `baseline-source/`, `baseline-bin/`, `initial.diff`: exact pre-LBT source and
  binaries, including earlier uncommitted work.
- `host-ops.S`, `guest-chain.S`, `assembler-tests.log`,
  `final-run/correctness.log`: encodings and correctness.
- `build-paired-bench.py`, `run-paired-bench.py`, `paired-final/`:
  reproducible same-process off/on measurements and per-case gates.
- `workloads-final/`: five-round isolated-library comparisons.
- `build-final.log`, `artifact-sha256.json`, `image-verification.json`:
  complete build and embedded-library verification.
- `source-delta.patch`, `source-sha256.json`, `device-state.json`: exact changes
  and pre-deployment device state.
- `deploy-20260920-210600/`: deployment/verification scripts, exact backup path,
  library hashes, zygote mappings and HWCAP, post-deployment correctness log,
  installed-library workload checks, crash buffer and final verification summary.

Build from the Android tree after envsetup/lunch:

```sh
m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests berberis_runtime_arm64_loongarch64_microbench berberis_host_tests systemimage vendorimage
```

`scripts/run-berberis-microbench.sh` runs correctness before standard benchmarks. `scripts/run-berberis-workloads.py` compares isolated
libraries. No application/package detection is used.

Semantics background: [ARM arithmetic](https://jia.je/unofficial-loongarch-intrinsics-guide/lbt/arm_integer/),
[x86 arithmetic](https://jia.je/unofficial-loongarch-intrinsics-guide/lbt/x86_integer/),
[flag transfers](https://jia.je/unofficial-loongarch-intrinsics-guide/lbt/state/).
The implementation follows the locally validated semantics, including the
subtraction C inversion; names alone do not imply AArch64-equivalent flags.
