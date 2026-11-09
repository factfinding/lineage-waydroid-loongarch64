# FP effects and deferred architectural writeback

Read `../../../DEVICE.md` completely before device operations. These helpers
stage private tests; they do not replace the installed bridge or set properties.

Build after envsetup/lunch:

```sh
m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests \
    berberis_runtime_arm64_loongarch64_microbench
```

From the workspace root, check the independent FP encodings and regenerate the
small sticky-exception oracle:

```sh
python3 lineage-waydroid-loongarch64/tests/fp-ir-writeback/check-encodings.py \
    --output logs/fp-ir-encodings
python3 lineage-waydroid-loongarch64/tests/fp-ir-writeback/generate-fp-oracle.py \
    --work logs/fp-ir-oracle \
    --output lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/fp_ir_sticky_oracle.inc
```

The decoder probe checks 320 assembled S/D scalar/vector operations, widths,
register aliases and bank effects. The FPSR oracle cross-checks GNU and LLVM
encodings and runs 288 inputs under QEMU AArch64; `--gnu-prefix`, `--qemu` and
`--clang` support non-system tools. Inputs include four rounding modes, FZ, DN,
signed zeros, denormals, infinities, signaling and quiet NaNs. FP results are
then overwritten, so sticky exception flags are independently verified.
The older interpreter is not a complete FP-flags oracle.

Device cases are `FpIRTest.*`, `DeferredWritebackTest.*`, and
`PersistentCodeCacheTest.DiskReloadRelocatesAndExecutesDirtyFaultSnapshot`.
They check all architectural register banks, width/zero/SP semantics, every
instruction prefix, direct versus emitting GPR analysis, branch entries and
exits, system/FP boundaries, actual asynchronous SIGUSR1, real PROT_NONE
load/store faults and a fault after persistent-code reload at another address.
The existing module owns these tests; no new presubmit module is introduced.

Run the full `scripts/run-berberis-microbench.sh` workflow before performance
comparisons. New microbench cases are `ir_writeback_gpr`, `ir_writeback_simd`,
`ir_fp_facts`, `ir_fp_live`, and `ir_writeback_memory`. All need `--integer-ir`.
Independent controls are `--no-fp-ir`, `--no-deferred-writeback`, and
`--no-recovery-snapshots`. These are compiler-test controls; production enables
the bounded implementation only through the existing hot-tier IR gate.

Use the same executable for both variants to avoid attributing linker-layout
changes to JIT code. For example:

```sh
python3 lineage-waydroid-loongarch64/tests/fp-ir-writeback/run-ab.py \
    --baseline /path/to/microbench --candidate /path/to/microbench \
    --disable-state-baseline --rounds 5 --iterations 1000000 \
    --benchmarks ir_writeback_gpr ir_writeback_simd ir_fp_facts ir_fp_live ir_writeback_memory \
    --output logs/fp-ir-writeback-ab
```

The helper checks staged hashes and output checksums, pins CPU 0, alternates
run order, and saves each timing plus 300 fresh translations per sample.
`--disable-fp-baseline` and `--disable-writeback-baseline` isolate each part.
Global cache/profiling/monitor settings are untouched; those features are
turned off only inside benchmark processes. Do not run other device benchmarks
concurrently. Constructed-region gains are not application speedup estimates.

For independent library-level checks use `scripts/run-berberis-workloads.py`
and `tests/simd-ir/run-workloads.py`, with the preserved old bridge and candidate.
See [implementation and measured limits](../../docs/BERBERIS_FP_IR_WRITEBACK_20260928.md).
