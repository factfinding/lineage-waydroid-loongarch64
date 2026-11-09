# Application math fallback oracle

These fixtures cover the ordinary instruction encodings found in the
2026-09-24 22:08 application fallback snapshot. They assemble AArch64 with
both GNU binutils and LLVM, require identical instruction bytes, and execute
the resulting freestanding reference program with QEMU AArch64.

Run the generators with GNU AArch64 binutils, LLVM 20 (`llvm-mc-20` and
`llvm-objcopy-20`), Clang and `qemu-aarch64` available. Each generator accepts
`--gnu-prefix` and `--qemu` overrides. From the integration repository:

```sh
python3 tests/math-coverage/generate-integer-oracle.py \
    --work /path/to/integer-oracle --output /path/to/math_integer_oracle.inc
python3 tests/math-coverage/generate-fp-oracle.py \
    --work /path/to/fp-oracle --output /path/to/math_fp_oracle.inc
python3 tests/math-coverage/generate-estimate-oracle.py \
    --work /path/to/estimate-oracle --output /path/to/math_estimate_oracle.inc
```

Copy the generated includes to Berberis `runtime/arm64/`, build
`berberis_runtime_arm64_loongarch64_tests`, and run `*MathCoverage*` on the
LoongArch64 device. See the workspace `DEVICE.md` before device operations.
The runtime test compares complete relevant register snapshots, NZCV/FPSR,
register aliasing, and both cached and uncached generated code. Integer
memory cases also compare written bytes and address writeback. Separate
fault tests check each structure-access recovery site; they do not claim
that partial memory stores are rolled back.

- Integer: 281 families, 1,069 variants, 3,207 assembled words, 25,656 ARM executions.
- FP/GPR: 303 variants, 909 assembled words, 1,861,632 ARM executions; all four
  rounding modes, FZ and DN combinations, edge values and deterministic random data.
- Reciprocal square root: 768 ARM executions, covering every one of the 384
  estimate-table buckets at both S and D precision.

The FP fixture uses QEMU directly as its expected-result source; the older
interpreter is not a universal oracle for floating-point semantics. The
interpreter is checked for the min/max paths corrected in this batch.
`math_observed.inc` preserves the exact 1,317 non-system instruction words
from the local profile separately from the generated semantic fixtures.

See [coverage and validation report](../../docs/BERBERIS_MATH_COVERAGE_20260924.md)
for the candidate identity, performance costs and deployment state.
