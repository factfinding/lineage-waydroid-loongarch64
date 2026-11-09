# Geekbench second coverage batch (2026-09-25)

Independent ARM execution oracles for the 18:06/18:38 fallback batch:
SABD, SADALP, SHADD, SHSUB, UHSUB, SRHADD, UABAL/2, SQABS, SQNEG,
scalar SQXTN, FACGT, fixed SCVTF, fixed vector FCVTZS and SIMD STNP.
Adjacent FACGE, UCVTF, FCVTZU and LDNP forms are covered too.

Both generators require GNU AArch64 `as`/`ld`, LLVM 20 `llvm-mc` and
`llvm-objcopy`, a Clang supporting the AArch64 target and `qemu-aarch64`.
Use `--gnu-prefix`, `--clang` and `--qemu` to select installed tools.
Each generator verifies GNU/LLVM encoding agreement before running a static,
libc-free ARM program under QEMU. The emitted `.inc` is consumed by the
LoongArch64 device runtime suite. Work directories retain the source,
assembled instructions, executable, binary reference output and JSON report.

```
python3 generate-oracle.py --work WORK/integer --output RUNTIME/geekbench2_oracle.inc
python3 generate-fp-oracle.py --work WORK/fp --output RUNTIME/geekbench2_fp_oracle.inc
```

Integer/memory: 73 form groups, 97 variants, five register-alias patterns,
64 input states (31,040 ARM executions). Hashes include all vector registers,
NZCV, FPSR and 4 KiB of memory. Tests separately verify unchanged GPRs/SP.
Pair-memory offsets include both immediate limits, zero and ±one element;
SP and unaligned addresses are included. Protection-page tests exercise every
individual host access and require precise recovery without partial register
commit. Saturation inputs include minimum signed values and cases with only
inactive lanes at those minima.

Floating point: 714 variants, three register-alias patterns, all legal fixed
fraction widths, 16 FPCR controls and 128 value states (4,386,816 ARM
executions). Values include infinities, quiet/signaling NaNs, subnormals,
integer extrema and rounding boundaries. Hashes include vectors, GPRs, NZCV
and FPSR. Device tests exercise both cache modes, force mixed-region vector
cache use, and check that host FCSR survives unchanged. These FP tests use
independent ARM results, rather than treating the existing interpreter as
a correctness oracle.

The deployment validation additionally runs both generated ARM executables
through the actual candidate/released native bridge and compares the full
output with QEMU. Private fallback profiles verify no tested ordinary opcode
was interpreted or rejected. This does not establish whole-app performance
or absence of other instructions in later workloads.
