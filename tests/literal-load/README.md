# Literal-load encoding fixture

`generate-encodings.py` cross-checks 84 LDR/LDRSW literal encodings using GNU
Binutils and LLVM. It covers W/X/S/D/Q destinations, zero registers, positive,
negative and zero offsets, and both imm19 range boundaries. Device tests compare
loaded bytes and sign extension with the original memory contents independently
of either translator, and test interpretation and both register-cache settings.

Separate device cases cover disabled memory, reserved encodings, vector-cache
coherence, recovery before either half of a Q load commits, and persistent-code
relocation with the original guest mapping protected against access.

```sh
python3 lineage-waydroid-loongarch64/tests/literal-load/generate-encodings.py \
    --work logs/literal-load-encodings \
    --output lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/literal_encodings.inc
```

Requires AArch64 GNU assembler and LLVM 20; `--gnu-prefix` selects another GNU
installation. Read `DEVICE.md` before running the LoongArch runtime tests.
