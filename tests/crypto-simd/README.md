# Independent ARM64 encoding and execution oracle

`generate-oracle.py` assembles each instruction with **GNU binutils and LLVM**,
compares their `.text` bytes, then runs those independently verified words using
QEMU's AArch64 implementation. It never asks Berberis to decode an instruction
or calculate an expected result. QEMU is an independent software implementation,
not validation on physical ARM hardware.

The checked-in `runtime/arm64/crypto_simd_oracle.inc` in the Berberis project
contains deterministic inputs, encodings and a 64-bit aggregate of destination
results for each form. Its LoongArch64 test executes the same one- and
three-instruction sequences through the interpreter and the JIT with register
mapping off/on, and also checks every untouched register, SP, flags, FP state
and final PC. Inputs cover zero, ones, signed boundaries and three random seeds;
register arrangements cover distinct sources, destination/source aliases,
source/source aliases, and register 31 (vector V31 versus integer ZR).

Regenerate from the workspace root with the tools on PATH:

```sh
python3 lineage-waydroid-loongarch64/tests/crypto-simd/generate-oracle.py \
    --work logs/crypto-simd-oracle \
    --output lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/crypto_simd_oracle.inc
```

Tool paths can be overridden with `--gnu-prefix`, `--llvm-mc`,
`--llvm-objcopy`, and `--qemu`. Versions and counts are recorded in `report.json`;
assembly, both object/binary versions, the executable and raw oracle results
remain in the work directory for inspection. The fixture is intentional test
source; the raw generated build products are not committed.

The initial oracle uses GNU binutils 2.42, LLVM 20.1.2 and QEMU 8.2.2, checking
130 forms / 650 encodings / 7,800 independent executions. Shift immediates cover
zero where legal, one, middle and full-width boundaries. This is a targeted
baseline SIMD/AES/SHA-1/SHA-256 slice, not coverage of every AdvSIMD or newer
SHA-512/SHA-3/SM extension instruction.
