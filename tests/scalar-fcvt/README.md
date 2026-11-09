# Scalar float-to-integer oracle

`generate-oracle.py` checks GNU/LLVM encoding agreement and independently
executes FCVTZS/FCVTZU from S/D to W/X under AArch64 QEMU. Coverage includes
signed zero, NaNs, infinities, subnormals, random bit patterns, signed/unsigned
32-bit and 64-bit saturation boundaries, and fractional values just below
INT32_MIN. All FPCR rounding/FZ/DN combinations and pre-existing FPSR bits
are exercised, including discarded WZR/XZR destinations.

The 24 encodings, 358 input vectors and 16 control settings produce 137,472
independent executions. Device tests compare all relevant GPR/vector state,
NZCV and cumulative FPSR, separately for interpretation and both register-cache
settings. QEMU is an independent software reference, not physical ARM hardware.

```sh
python3 lineage-waydroid-loongarch64/tests/scalar-fcvt/generate-oracle.py \
    --work logs/scalar-fcvt-oracle \
    --output lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/scalar_fcvt_oracle.inc
```

Requires AArch64 GNU assembler/linker, LLVM 20 and AArch64-capable Clang, and
`qemu-aarch64`. Alternate paths use `--gnu-prefix`, `--clang`, and `--qemu`.
On the device run `berberis_runtime_arm64_loongarch64_tests` with
`--gtest_filter='*ScalarFcvtOracleTest*'` after following `DEVICE.md`.

The W-from-S lowering keeps ordinary finite values in the native FP pipeline,
checks fractional bits explicitly for IXC, and handles exceptional inputs in
out-of-line LoongArch code inside the same generated region. A long-region
device test forces both paths with mapped GPR destinations. It does not invoke
the interpreter or runtime dispatcher between conversion and continuation.
