# Antutu instruction coverage and long-branch regression

`generate-integer-oracle.py` independently assembles all vector SQ/UQXTN,
SQ/UQSHRN and SQR/UQRSHRN shifts, indexed UMULL/UMLAL/UMLSL, and TBX tables
with GNU and LLVM. It runs each alias against eight input states in AArch64
QEMU and records all vector registers, NZCV, FPSR, and preserved state.

`generate-fp-oracle.py` covers FRECPE S/D scalar/vector, FMAX/MIN/NMV reductions,
and FP16 FCVTL/N high/low forms with aliases, special values, and all 64
combinations of rounding, FZ, DN, AHP, and FZ16. JIT results are compared to
QEMU directly: the existing FP interpreter is not the numerical oracle.

`generate-half-exhaustive.py` covers every half bit pattern under 16 conversion
controls, including signaling/quiet NaNs and alternative half precision.

Each takes `--work DIR --output FILE`; use `aarch64-linux-gnu-as/ld`,
`llvm-mc-20`, `llvm-objcopy-20`, `clang`, and `qemu-aarch64` on PATH.
The integer/FP generators also accept `--gnu-prefix`, `--qemu`, and `--clang`.
Generated includes belong in Berberis `runtime/arm64/antutu_*_oracle.inc`.

`AntutuCoverageTest` checks the 79 observed instruction words and executes
all six conditional host branches taken/not-taken, forwards/backwards,
beyond their short ranges. The assembler tests cover exact limits and
131,088 bytes, the distance in the September 25 Antutu assertion.
Device tests compare JIT with register mapping both enabled and disabled;
mixed regions verify alias/cache coherence. Keep device evidence and build
products in workspace logs, not this source directory.
