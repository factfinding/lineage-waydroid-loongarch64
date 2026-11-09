# SIMD shift, dot-product and byte-reverse coverage

`generate-oracle.py` assembles every legal immediate of vector/scalar SSRA,
USRA and SLI, both vector widths of REV16, and signed/unsigned dot products in
whole-vector and indexed forms (all four indexed lanes). GNU and LLVM must
agree on every encoding. The generated standalone AArch64 program executes
under QEMU and hashes all vector registers, NZCV and FPSR. Five register
alias patterns and eight input states cover negative bytes, extrema,
accumulator wraparound and V31. The hash protocol retains the padding fields
of the existing integer oracle so results are reproducible with that harness.

Required tools: AArch64 GNU binutils, LLVM 20, Clang, and qemu-aarch64.
The generator accepts `--gnu-prefix`, `--clang` and `--qemu` overrides.

```bash
python3 tests/simd-tail/generate-oracle.py \
    --work ../logs/simd-tail-oracle \
    --output ../lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/simd_tail_oracle.inc
```

The owning `runtime/arm64/simd_tail_loongarch64_test.cc` compares the ARM hashes
with interpreter and JIT runs in both register-mapping modes. It also checks
mixed regions across every immediate/lane and alias pattern, preserving
NZCV, existing FPSR/QC and FPCR, plus acceptance of all six recorded opcodes
and rejection of reserved shift widths. These are included in the existing
`berberis_runtime_arm64_loongarch64_tests` module; use `--gtest_filter=*SimdTail*`
for the narrow run. Read `DEVICE.md` before device operations.

Generated execution binaries, object files and logs belong under workspace
`logs/`; only the source generator and reproducible expected-result include
belong with source.
