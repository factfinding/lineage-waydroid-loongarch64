# SIMD narrowing, interleaved loads and fixed-point conversion oracle

The generator assembles all 411 supported forms with GNU binutils and LLVM,
compares all 1,233 instruction words, then executes 56,484 cases under QEMU
AArch64. Berberis does not supply either the expected encoding or output.

Coverage: XTN/XTN2 B/H/S narrowing, signed/unsigned W/X to S/D conversions with
all 1..32/64 fractional-bit counts, and LD2 B/H/S/D shapes with no writeback,
immediate writeback or register writeback. The fixture covers self-aliases,
V31/V0 register-list wrap, WZR/XZR and SP. Conversion inputs include precision
boundaries and integers that expose binary64-to-binary32 double rounding.
All four rounding modes and cumulative exception flags are checked.

```sh
python3 tests/simd-fixed/generate-oracle.py \
    --gnu-prefix aarch64-linux-gnu- --qemu qemu-aarch64 \
    --work /path/to/oracle-output \
    --output /path/to/binary_translation/runtime/arm64/simd_fixed_oracle.inc
```

The corresponding device tests are `AllForms/SimdFixedOracleTest.*`,
`SimdFixedTest.*`, and
`LoongArch64RuntimeLibraryTest.LiteLd2FaultCommitsNeitherVectorNorWriteback`.
They check the interpreter, JIT with mapping disabled, and JIT with mapping
enabled against the independent expected hashes. LD2 tests also exercise
unaligned tagged pointers, guard-page faults on either read, and unchanged
architectural state before recovery. The decoder rejects reserved forms.

Tests program/read LoongArch FCSR directly; they check the generated arithmetic,
not the separate guest MSR/MRS FPCR/FPSR implementation. This also avoids the
existing installed libm `fetestexcept` implementation reading Cause[28:24]
instead of cumulative Flags[20:16]. The latter issue is recorded separately in
the 2026-09-24 optimization report; libm is not modified by this patch.

Targeted performance scenarios in `berberis_runtime_arm64_loongarch64_microbench`
are `--benchmark simd_xtn`, `--benchmark simd_fixed`, and `--benchmark simd_ld2`.
Add `--interpreter` for the corresponding execution control; run correctness
first and alternate modes on the same idle, pinned CPU.
