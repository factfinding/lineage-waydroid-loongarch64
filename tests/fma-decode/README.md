# Scalar FMA decode regression (2026-09-26)

`generate-oracle.py` independently assembles 1,863 scalar FMA encodings with
GNU and LLVM, requires matching machine code, then executes four finite,
exact-arithmetic input states under AArch64 QEMU. It covers all S/D
FMADD/FMSUB/FNMADD/FNMSUB variants, all 32 addend registers, seven register
overlap patterns, and all 71 Genshin FMADD words in `observed.json`.

The generated `fma_decode_oracle.inc` is consumed by
`runtime/arm64/fma_decode_loongarch64_test.cc`. Eighteen parameterized cases
check interpreter and JIT results (register mapping off/on), complete region
translation, inactive lanes, untouched registers and mixed regions that read
FMA destinations before and after the write. The mixed-region tests catch an
incorrect classification as a write-through SIMD destination even if dispatch
alone is fixed.

The old SQSHL/UQSHL immediate decoder claimed scalar floating-point encodings
with Ra=29 before rejecting them. Both dispatch and cache analysis now share a
predicate for the complete legal SIMD shape. The previous independent boundary
SIMD suite continues to cover 2,960 legal saturating-shift encodings.

The independent reference also exposed an older FMSUB exact-cancellation sign
bug: negating LA FMSUB's rounded result produces -0 instead of ARM's +0.
The lowering now negates Rn's sign bit before FMADD. These tests do not claim
complete scalar FPCR, FPSR, exceptional-value or rounding-mode coverage; that
broader existing limitation remains tracked separately.

Generate from the workspace root with the desired tool paths:

```sh
python3 lineage-waydroid-loongarch64/tests/fma-decode/generate-oracle.py \
    --observed lineage-waydroid-loongarch64/tests/fma-decode/observed.json \
    --work /path/to/oracle-work \
    --output lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/fma_decode_oracle.inc \
    --gnu-prefix aarch64-linux-gnu- --qemu qemu-aarch64 --clang clang
```

The standalone `oracle` executable emits reference hashes to stdout and its
process mappings to stderr. Run it with `berberis_program_runner_arm64` and the
candidate/installed translator, threshold=0, gear=1 and a private fallback
monitor directory. Require byte-identical stdout and no FMA rejection/actual
interpretation records; matching output alone could hide interpreter fallback.
Local build, red/green tests, deployed-library probe and rollback evidence are
under `logs/jit-fma-decode-20260926/`.
