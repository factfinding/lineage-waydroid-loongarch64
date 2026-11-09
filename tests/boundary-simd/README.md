# 2026-09-25 SIMD and runtime-boundary coverage

`generate-oracle.py` assembles every legal scalar/vector USQADD, URSHL,
SQSHL/UQSHL immediate and LD1R–LD4R form with GNU and LLVM and requires identical
encodings. QEMU AArch64 independently executes 707 variants × 5 register alias
patterns × 272 input states: 3,535 encodings and 961,520 executions. Inputs cover
all 256 low-byte variable shifts, saturation boundaries, inactive lanes,
register-list wrapping, SP, unaligned memory and all three addressing forms.
The generated include is consumed by interpreter and LoongArch JIT tests with
register mapping disabled/enabled. Additional tests cover mixed cached regions
and a fault at each individual structure read, requiring no partial state commit.

`runtime-probe.c` and `runtime-probe.s` are freestanding AArch64 Linux programs.
They exercise SVC returns/errors, clock frequency/counter consistency, signal
handling with SA_RESTART during a blocking read, process-style clone/wait,
shared-VM clone/thread exit, and 128 rewrites/executions of the same code address
with DC CVAU + DSB + IC IVAU + ISB. The probe prints the loaded Berberis mappings
to stderr so testing a private candidate can be distinguished from the installed
library. QEMU and Berberis must print the same success line.

The runtime unit suite also verifies all MRS/MSR register operands, sticky FPSR,
FPCR rounding via FRINTX, ambient FCSR preservation, region termination, pending
signal polling, selective IC IVAU invalidation, and persisted helper relocation
across a fresh exec. SVC calls the existing syscall compatibility implementation;
it never emits a raw host syscall or invokes the interpreter decoder.

Build/validation evidence, tool versions and exact commands are in
`logs/jit-boundary-simd-20260925/` in the local workspace. This is a library-only
update; it does not rebuild or replace Android images.

## Existing limitation found while checking FPCR

A separate trial with scalar FADD (`0x1e222820`, 1.0 + 2^-24) confirmed the old
scalar binary-FP lowering still uses ambient host FCSR and does not merge its
exception flags into guest FPSR. That behavior predates this batch; direct MSR
stores preserve the interpreter's existing LoongArch contract. This batch does
not claim complete FPCR/FPSR semantics for those older arithmetic lowerings.
`focused-1.log` retains the failing values; the FRINTX test independently verifies
the new MSR-to-FPCR-aware-operation path. A later arithmetic audit should cover
FADD/FSUB/FMUL/FDIV and scalar FMA together with independent ARM FP references.
