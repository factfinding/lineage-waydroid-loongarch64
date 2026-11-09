# Carry arithmetic oracle

`generate-oracle.py` independently assembles ADC, ADCS, SBC and SBCS, with
32-bit and 64-bit operands, using GNU Binutils and LLVM. Both assemblers must
produce identical instruction words. A freestanding AArch64 QEMU executable
then produces expected fingerprints over results and all NZCV bits.

Coverage: 64 encodings, eight source/destination/zero-register alias patterns,
377 boundary/random operand pairs and all 16 initial NZCV states: 386,048
independent executions. The device fixture checks interpretation and both JIT
register-mapping settings against these fingerprints. A mixed ADD/ADCS/SBCS/
ADC/CSET/EOR region additionally checks carry propagation across IR and LBT
boundaries. QEMU is an independent software reference, not physical ARM hardware.

From the workspace root:

```sh
python3 lineage-waydroid-loongarch64/tests/carry/generate-oracle.py \
    --work logs/carry-oracle \
    --output lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/carry_oracle.inc
```

Requires AArch64 GNU assembler/linker, LLVM 20 and AArch64-capable Clang, and
`qemu-aarch64`. Alternate paths use `--gnu-prefix`, `--clang`, and `--qemu`.
Run `berberis_runtime_arm64_loongarch64_tests --gtest_filter='*Carry*'` on the
LoongArch device after following `DEVICE.md`. Generated objects/executables
belong in `--work`, not source control.
