# Application fallback coverage, third batch

These independent GNU/LLVM + AArch64 QEMU fixtures cover the specific shapes
seen in the September 24 application profiles:

- Scalar SIMD lane moves and vector DUP; ZIP/UZP/TRN at every legal lane width.
- USHLL/USHLL2, UADDW/USUBW and their high-half forms, UMLAL/UMULL,
  MLA/MLS, integer ADDP/NEG, variable USHL and PMULL/PMULL2.
- ST2 at every legal element/vector width, with no writeback, immediate
  post-index and register post-index, including wrapping vector lists.
- Scalar FCVTZS/FCVTZU S/D to W/X with every legal fixed-point scale.
- S/D FSQRT, scalar S/D conversion and S/D FCVTN/FCVTL (including the `2` forms).

The floating-point fixtures include signed zeros, infinities, signalling and
quiet NaNs, subnormals, saturation/tininess boundaries, random bit patterns,
all four rounding modes, FZ/DN combinations and pre-existing exception flags.
They check values, inactive lanes, register aliases, NZCV and cumulative FPSR.
QEMU is an independent software reference, not physical ARM hardware.

Run from the workspace root (each generator also accepts `--gnu-prefix`,
`--qemu` and `--clang`):

```sh
python3 lineage-waydroid-loongarch64/tests/fallback-coverage3/generate-oracle.py \
    --work logs/coverage3-integer-oracle \
    --output lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/coverage3_oracle.inc
python3 lineage-waydroid-loongarch64/tests/fallback-coverage3/generate-fixed-oracle.py \
    --work logs/coverage3-fixed-oracle \
    --output lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/fixed_fcvt_oracle.inc
python3 lineage-waydroid-loongarch64/tests/fallback-coverage3/generate-unary-fp-oracle.py \
    --work logs/coverage3-unary-oracle \
    --output lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/unary_fp_oracle.inc
python3 lineage-waydroid-loongarch64/tests/fallback-coverage3/check-atomics.py \
    --work logs/coverage3-atomic-encodings
```

Prerequisites: AArch64 GNU Binutils, LLVM 20 tools, Clang and `qemu-aarch64`.
The atomics checker verifies 240 LDCLR/LDEOR/LDSET encodings independently;
device tests check old values, memory, register aliasing, all four ordering
variants and concurrent linearization. Unaligned bitwise atomics exit before
changing memory/registers and retain the runtime's existing alignment/signal
fallback; these tests do not claim to repair that broader runtime behavior.

Build `berberis_runtime_arm64_loongarch64_tests` with at most `-j8`.
After reading `DEVICE.md`, run the full suite and fresh-exec cache test with
`scripts/run-berberis-persistent-cache.py --output NEW_DIRECTORY`.
Additional tests exercise mixed regions, ST2 writeback after a page fault,
relocated internal branches and FP state. No fixture deploys a system library.

Instruction microbenchmarks are available through the existing
`berberis_runtime_arm64_loongarch64_microbench --benchmark NAME` interface:
`general_lane_copy`, `general_zip_bytes`, `general_unsigned_wide`,
`general_pair_add`, `general_st2`, `general_bitwise_atomic`,
`general_fp_narrow`, `general_fp_widen`, `general_fp_sqrt`,
`general_fp_fixed_to_int`, `general_pmull`, and `general_ushl`.
Use `--interpreter` for the corresponding interpretation measurement and
`BERBERIS_FALLBACK_MONITOR=0` for an isolated benchmark process.
