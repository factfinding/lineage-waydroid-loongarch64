# General SIMD instruction oracle

`generate-oracle.py` checks GNU Binutils and LLVM encoding agreement, then runs
those words in a freestanding AArch64 executable under QEMU. Expected values
are not produced by the Berberis decoder or interpreter. It covers FMOV S/D
immediates, legal integer MOVI/MVNI immediates, all UMOV lanes, consecutive LD1/
ST1 lists, unsigned CMHS, ADDV, all legal integer CMEQ vector/scalar/zero
forms, vector REV32, UMAXP, and LD1R B/H/S/D with both Q widths and all three
addressing forms. The device tests compare interpretation and
both register-cache settings with the independently generated fingerprints.

The sibling `../fp-compare/` oracle covers S/D FCMP, FCMPE, FCCMP and FCCMPE,
including all conditions, signed zeros, infinities, quiet/signalling NaNs,
subnormals and FZ. The `../vector-fcvt/` oracle covers S/D vector FCVTZS/FCVTZU,
including saturation boundaries, all FPCR rounding/FZ/DN combinations and
mixed vector lanes. Fingerprints include NZCV and cumulative FPSR, with prior
exception bits set. QEMU is an independent software reference, not ARM hardware.

Prerequisites: AArch64 GNU assembler/linker, LLVM 20 `llvm-mc`/`llvm-objcopy`,
Clang with AArch64 support, and `qemu-aarch64` (validated with Binutils 2.42,
LLVM 20.1.2 and QEMU 8.2.2). From the workspace root:

```sh
python3 lineage-waydroid-loongarch64/tests/general-simd/generate-oracle.py \
    --work logs/general-oracle \
    --output lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/general_simd_oracle.inc
python3 lineage-waydroid-loongarch64/tests/fp-compare/generate-oracle.py \
    --work logs/compare-oracle \
    --output lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/fp_compare_oracle.inc
python3 lineage-waydroid-loongarch64/tests/vector-fcvt/generate-oracle.py \
    --work logs/vector-fcvt-oracle \
    --output lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/vector_fcvt_oracle.inc
```

Each script accepts `--gnu-prefix`, `--qemu` and `--clang` for non-PATH tools.
Set the normal `LD_LIBRARY_PATH` when using unpacked host tool packages.
The generated `.inc` files are deterministic test fixtures; the runner objects,
executables, raw output and tool-version reports remain in `--work`.

Build `berberis_runtime_arm64_loongarch64_tests`, then follow `DEVICE.md` and
run `scripts/run-berberis-persistent-cache.py --output NEW_DIRECTORY` for the
complete correctness suite and separate cross-process cache test. No library
is deployed by that runner. Additional device tests exercise reserved forms,
disabled guest memory, tagged/unaligned pointers, register-cache dependencies,
and recovery after each faultable LD1 word before destination/writeback commit.

The `../carry/`, `../scalar-fcvt/`, and `../literal-load/` fixtures cover the
September 24 fallback-monitor additions. General SIMD now has 152 families,
30,036 checked encodings and 120,144 independent ARM64 executions.
