# Full-width floating-point spans

This extends the existing hot-region FP effect nodes with execution-state reuse.
Only the audited 128-bit math subset participates: FMLA/FMLS, indexed FMUL,
FABD, FSQRT, D-vector comparisons/min/max, FABS/FNEG. Scalar, pair, conversion,
reciprocal, S-vector comparisons/min/max, ordinary vector FADD/FSUB/FMUL/FDIV,
and other instructions keep their
existing boundary and lowering. Operation order and individual exception tests
are preserved; no reassociation or fast-math is enabled.

For at least two consecutive eligible instructions of one lane width, the emitter keeps
host FCSR, guest FPCR and pending FPSR in caller-saved a3/a4/a5. a6 holds runtime
normal-or-zero input validity for the five existing vector-cache slots in D spans.
The existing batched S-vector guard is retained: per-operand validity branches
did not improve its measured execution time and increased code size. Writes
invalidate the destination's bit; every slow return clears all bits. This does
not infer that a result is normal merely because its inputs were normal.

The fast result remains temporary until all checks pass. An out-of-line slow
entry captures the preceding dirty-register masks, synchronizes those values
and accepted flags, restores host FCSR, and recomputes with the existing ARM
math leaf. A shared resume leaf reopens the environment; both paths meet before
the common destination commit. This avoids using Finalize's unrelated final
compiler state for earlier slow exits. Non-FP instructions, lane-width changes,
internal branch entries and generated-code exits close the environment.
Ordinary integer memory retains the existing register recovery snapshots, with
FP environment state already synchronized before the access. Host FCSR is
restored only when its current value differs from the saved value: unconditional
writes serialize the FP pipeline and regressed the two indexed multiplies in LU.
Extended destination caching is limited to instructions that actually enter
a deferred FP span; unrelated and cold region mappings retain their old rules.

This is a bounded cache optimization, not a general SSA allocator. r21, tp,
s7 (guest PC), s8 (ThreadState), s0–s6 and vr4–vr8 retain their existing roles.
a3–a6 must not be used by any future lowering admitted to this span. The slow
leaves do not call external helpers, access guest memory or exit generated code.
Asynchronous signal tests verify the existing pending-signal/backedge protocol;
they do not establish the correctness of the entire guest signal ABI.

`generate-oracle.py` independently assembles the sequences with GNU and LLVM,
executes every prefix in QEMU AArch64, and writes full vector/FPSR expectations.
Six sequences, six prefixes, eight FPCR modes and sixteen inputs produce 4,608
expectations. They cover both lane widths, aliasing, upper-lane exceptions,
NaNs, infinities, signed zeros, subnormals, before-rounding underflow and overflow.
Both guard-reuse settings run against the same expectations. The existing broad
math oracle also runs a separate mapped FP IR mode.

```sh
python3 tests/fp-span/generate-oracle.py \
    --work /path/to/oracle-work \
    --output /path/to/binary_translation/runtime/arm64/fp_span_oracle.inc \
    --gnu-prefix /path/to/aarch64-linux-gnu- \
    --qemu /path/to/qemu-aarch64
```

Before running device commands, read `../DEVICE.md`. `run-ab.py` stages private
executables, pins CPU 0, alternates order over five rounds, disables persistent
caching/monitoring only in each test process, and compares the same executable
with `--disable-spans-baseline` or `--disable-guards-baseline`. It does not change
the installed bridge or global properties. Architectural correctness comes from
the independent oracle and boundary tests, not the microbenchmark checksum.

```sh
python3 tests/fp-span/run-ab.py \
    --candidate /path/to/microbench --baseline /path/to/microbench \
    --disable-spans-baseline --rounds 5 --iterations 1000000 \
    --benchmarks fp_span_fma_s fp_span_fma_d fp_span_add_s fp_span_add_d \
    --output /path/to/new-results
```

The two `fp_span_add_*` scenarios are unchanged-path controls, despite their
common naming prefix. They must retain the previous tiny code size and timing.
An early experiment routed ordinary vector arithmetic through the guarded ARM
math implementation; it substantially increased cost and was excluded from this
optimization. The existing `TranslateVectorFpBinary` does not fully maintain
FPCR/FPSR; that preexisting semantics limitation is not repaired by this work.
Do not compare that path against a fully checked implementation as equivalent
floating-point semantics.
