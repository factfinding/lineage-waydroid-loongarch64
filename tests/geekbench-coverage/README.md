# Geekbench integer SIMD oracle

Independent ARM reference for the 2026-09-25 Geekbench coverage batch: SRI,
scalar D ADD, SADDLP, SADDLV, SRSHL, UABDL/2 and SABA. GNU binutils and LLVM 20
must agree on every instruction encoding. A freestanding AArch64 program runs
under QEMU and produces hashes of all vector registers, NZCV/FPSR and a fixed
memory sentinel. The device suite checks interpreter, JIT without register
mapping, and JIT with mapping against the same results.

From the workspace root, with AArch64 binutils, QEMU user, LLVM 20 and Clang
available:

```bash
python3 lineage-waydroid-loongarch64/tests/geekbench-coverage/generate-oracle.py \
    --work logs/geekbench-oracle-reproduction \
    --output lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/geekbench_oracle.inc \
    --gnu-prefix aarch64-linux-gnu- \
    --qemu qemu-aarch64 \
    --clang clang
```

The checked-in generator covers 40 instruction shapes, 272 variants and five
register-alias arrangements (1,360 encodings), each with 264 input states:
359,040 ARM executions. Inputs cover every legal SRI shift, all 256 SRSHL shift
bytes, signed boundaries and mixed register contents. Register overlap includes
all operands in V31. The companion device tests additionally check mixed-region
cache coherence, GPR/SP/FPCR preservation, observed application encodings and
reserved encodings. Adjacent TRN1/MOVI/MVNI encodings remain legal.

Device test filter: `*Geekbench*` (42 cases). Read `DEVICE.md` before accessing
the device. The ordinary full suite and separate cross-exec test are run by
`scripts/run-berberis-persistent-cache.py`.

Evidence for this batch is in `logs/jit-geekbench-coverage-20260925/` in the
local workspace, including GNU/LLVM binaries, reference output, frozen source,
release-library probes, full regression and deployment records. Probe fallback
profiles still contain deliberate FPCR/FPSR writes and SVC boundaries; the
1,360 tested integer SIMD encodings must not appear there.
