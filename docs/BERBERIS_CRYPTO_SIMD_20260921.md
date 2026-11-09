# SIMD, crypto and bit-operation JIT coverage

Date: 2026-09-21. Status: library **deployed** to the local LoongArch64 device
after isolated validation. Full images were not rebuilt or replaced for this
slice. No application profiling or reset collector was restarted. Existing
IR/optimization settings and application data were preserved.

## Motivation and scope

The [Geekbench capture](BERBERIS_GEEKBENCH_CAPTURE_20260921.md) attributed 68.27%
of sampled application user cycles to interpreter decoding/execution. It
identified SIMD, AES/SHA and single-source integer handler families, but did
not record exact guest instruction words or subphase boundaries. This change
adds a generic, independently checked subset of those families. It does not
claim to cover every fallback in that capture or predict a Geekbench score.

| Family | JIT coverage in this slice |
| --- | --- |
| AES | AESE, AESD, AESMC, AESIMC |
| SHA-1 | SHA1C, SHA1P, SHA1M, SHA1H, SHA1SU0, SHA1SU1 |
| SHA-256 | SHA256H, SHA256H2, SHA256SU0, SHA256SU1 |
| Integer unary | RBIT, REV16, REV/REV32, CLZ, CLS; legal W/X forms |
| Integer SIMD | ADD/SUB at 8/16/32/64-bit element widths; MUL at 8/16/32-bit widths |
| Vector immediate shifts | SHL, USHR, SSHR at all legal vector widths and shift amounts |
| Other integer SIMD | NOT, byte RBIT, CLZ/CLS at 8/16/32-bit widths, ORN, BIT, BIF |

Existing CLZ/REV and 32-bit vector arithmetic/shift lowerings are consolidated
into the expanded implementations; they are not all newly supported opcodes.
Scalar shifts, additional floating-point shapes, polynomial multiplication and
newer SHA-512/SHA-3/SM extensions remain outside this slice.

AES uses LSX byte operations. Its substitution step scans 16 fixed table rows
and selects bytes with vector shuffles; the generated code introduces no
secret-dependent table address or branch. This is not a formal microarchitectural
constant-time audit. SHA rounds and schedules use integer/LSX instructions.
These instructions execute entirely in generated code without calling the
interpreter or a host crypto library.

Destinations write through to `ThreadState`, and audited full-width SIMD cache
entries are updated together. Q=0 destinations clear their upper half before
cache update. SHA1H clears all but its low 32-bit result. Register 31 follows
the appropriate vector-register or integer-zero-register semantics. Scratch
registers do not overlap cached GPRs, LSX vr4–vr8, r21 or the thread register.
NZCV, FPCR and FPSR are preserved. Reserved encodings still leave the JIT.

## Independent encoding and semantic validation

[The oracle generator](../tests/crypto-simd/README.md) uses GNU binutils 2.42
and LLVM 20.1.2 to assemble **650 encodings across 130 forms**. The two `.text`
byte streams agree. QEMU AArch64 8.2.2 executes those words to generate
**7,800 independent reference results**, without consulting Berberis's decoder
or interpreter. QEMU is a software reference, not physical ARM hardware.

The checked-in test fixture covers distinct registers, destination/source and
source/source aliases, V31/ZR, zero/ones/sign boundaries and three random seeds.
Each case executes once and three times through Berberis's interpreter and
through JIT regions with register mapping off/on, checking result aggregates,
untouched registers, SP, NZCV, FP state and final PC. Repeated sequences exercise
cache updates. The sampled shift amounts cover boundary/middle values, not
every immediate. The implementation accepts all legal immediates.

Nine reserved encodings are rejected with mapping off/on; LLVM independently
reports all nine as unknown. The pre-existing rejection test was updated to
remove four now-supported 8H/2D shifts, whose results have independent oracle
coverage. Its remaining scalar/floating-point/compare rejection checks remain.

Validation passed:

- **417/417 device runtime tests**, including 131 new tests.
- **26/26 host LoongArch assembler tests**, including 26 newly checked host
  instruction encodings in one additional test.
- `m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests
  berberis_runtime_arm64_loongarch64_microbench` and `m -j8 berberis_host_tests`.
- **49/49 paired execution and generated-size gates**, at the existing 3% limit.
- **Eight compiler-generated ARM64 workload gates**, with independently modeled
  checksums and the actual candidate shared library selected in a private path.

## Measurements and tradeoffs

Host: Loongson 3A6000, 4 KiB pages; tests pin their own process to CPU 0.
Integer IR and existing optimizations remain enabled. No background application
sampling is involved. Microbenchmarks measure warm execution of 64-instruction
sequences, including region-entry overhead; they are not complete algorithms
or application measurements.

Five alternating runs, 100,000 timed iterations per new sequence:

| Sequence | Interpreter ns/guest | JIT ns/guest | Speed ratio | Host bytes/region |
| --- | ---: | ---: | ---: | ---: |
| AESE + AESMC | 32.2566 | 6.4458 | 5.00x | 14,496 |
| AESD + AESIMC | 38.0410 | 8.4462 | 4.50x | 15,904 |
| SHA-1 rounds/schedule | 17.1610 | 7.1747 | 2.39x | 7,776 |
| SHA-256 rounds/schedule | 23.9986 | 18.3415 | 1.31x | 25,188 |
| Unary bit operations | 26.1631 | 0.4991 | 52.42x | 1,244 |
| Integer SIMD mixture | 153.0332 | 0.4735 | 323.20x | 1,252 |

All JIT/interpreter sequence checksums match. The very large simple-integer/SIMD
ratios reflect removal of generic per-instruction/per-lane interpretation;
they must not be presented as whole-program speedups. Crypto expansion costs
more code space, particularly SHA-256; tighter schedules or shared generated
routines remain possible follow-up work.

The first separate-process old/new comparison showed three execution outliers
(+3.6% to +6.3%). A same-process harness linking the saved baseline and final
candidate translators then alternated seven pairs of 3,000,000 iterations:
all **49** controls pass, maximum median slowdown **1.39%**, with unchanged
region sizes. Separate five-pair, 5,000,000-iteration checks of the three
outliers confirm byte-identical generated code and changes of +0.75%, -0.20%
and -0.07%. Raw initial failures are retained rather than discarded.

A cheap instruction-class prefilter avoids imposing the full new decoding
chain on ordinary integer/branch/memory instructions. Their representative
compilation controls are near baseline. Some existing SIMD/mixed compilation
controls still increase roughly **6–16%** (maximum 16.47% in `simd_umovs`),
measured over batches of 500 translations. This is an explicit compilation
tradeoff, not an execution-gate failure.

The eight general workloads use five alternating baseline/candidate rounds,
2,000 timed calls after 1,100 warm-up calls. Sustained changes range from
**-0.11% to +0.39%**, and first-invocation changes from **-2.75% to +1.04%**.
These workloads mostly avoid the newly supported fallback families, so their
unchanged performance is a regression control, not evidence of broad speedup.
An application/Geekbench comparison remains to be run after deployment.

## Candidate and evidence

Candidate `libberberis_arm64.so`:

- SHA-256: `51304fdb0b8a4de1ad729596d9b2ededc5d355b22473a3be932c4224adbffc8f`
- Build ID: `122d2c7b8264275150a2cea0f6f55d01`

The installed library now matches the candidate above. The previous library
`23f59ef0d30b8bdb7c6c3e06d7ddd7ef66402e8639cb2c84eb7bc8a16fdb9fc8`
is preserved in the deployment backup below. The host boot ID remained `f1c9c9c6-ac26-4143-9b65-9c2927ef90b5` during validation.

Evidence: `logs/jit-crypto-simd-20260921/`, especially:

- `oracle/report.json`, dual assembler outputs and QEMU raw reference results;
- `reserved-disassembly.txt`, `assembler-tests.log`, `correctness-prefilter.log`;
- `build-prefilter.log`, `candidate/`, `baseline/`, `implementation.patch`;
- `bench-new-final/`, `paired-final/`, `regression-gate.txt`, `identity-controls/`;
- `workloads/` (shared-library selection, all raw runs, checksums and medians).

The isolated paired harness and run scripts remain with the evidence. The
normal microbenchmark accepts `crypto_aes`, `crypto_aes_inverse`, `crypto_sha1`,
`crypto_sha256`, `bit_unary`, and `simd_integer` explicitly; pass `--interpreter`
for its comparison. The legacy `--benchmark all` set stays stable for old
baseline files.

## Deployment validation

The user authorized deployment on September 21. The overlay library was
replaced atomically after stopping Waydroid, then the graphical session was
started as `noctis`. Android reported ready at 23:33:30 UTC+08:00 and
`sys.boot_completed=1`. The effective library hash and new zygote mapping
match the deployed candidate. Runtime properties match the pre-deployment
snapshot: `berberis.mode=lite-translate-or-interpret`, integer IR enabled,
existing optimization defaults retained and profiling disabled.

Post-deployment checks pass:

- **417/417** device runtime correctness tests;
- **8/8** compiler-generated ARM64 workload checks using the installed shared
  library and device-default settings, without a private library override;
- **7,800** independently assembled ARM64 result records match the QEMU output
  byte for byte when run through the installed program runner/library. Only
  this diagnostic process uses `BERBERIS_JIT_THRESHOLD=0` to exercise immediate
  JIT dispatch; no persistent threshold was changed;
- Android remains booted, the host boot ID is unchanged and the crash buffer
  is empty at the end of validation.

Backup: `/var/lib/waydroid/deploy-backups/20260921-233200-jit-crypto-simd/libberberis_arm64.so`.
Its SHA-256 is the previous `23f59ef0…` value above. For rollback, stop Waydroid,
restore this exact file to the overlay library path recorded in `DEVICE.md`,
then restart the container and the `noctis` session. Do not replace images or
clear application data for this rollback.

Deployment scripts, before/after settings, hashes, loaded-library mappings,
correctness output and raw installed-library oracle output are retained under
`logs/jit-crypto-simd-20260921/deploy-20260921-233200/`. This deployment validation
is not a new Geekbench score or an application-wide performance comparison.
