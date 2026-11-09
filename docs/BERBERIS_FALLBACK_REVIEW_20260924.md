# Multi-application fallback recording review, 2026-09-24

Collected at 14:53–14:54 CST without restarting applications or changing the
monitor, JIT, IR or cache switches. Recording remains enabled. The mounted
library SHA-256 is
`bf493a7b094da81511e0fa2ac4cda3a495788f4a16a62db414e823a194273add`,
build ID `a3f710d92215b4909d0b8f6be04ba5ff`. system_server remains PID 454 and
the host boot ID is unchanged from deployment.

## Scope and counting

The export contains 41 retained process profiles. This analysis selects the
30 profiles from the final deployed build, spanning 14 package names, and
subtracts the deployment-verification snapshot (`final-records-2`) where the
complete process identity matches. Eleven packages have additional recorded
events. Older translator builds are excluded. Newly observed identities use
their retained cumulative counters; files already overwritten by the four-file
per-app retention policy cannot be reconstructed.

The retained increment contains 4,203,381,538 interpreted instruction attempts,
1,740,639,328 cached-interpreter batch entries and 23,677 JIT rejection events.
These are not counts of unique unsupported instructions. Supported companions
in an interpreter batch are included in the first number. Rejection or cached
entry evidence identifies candidates for source review, not automatic proof
that the entire mnemonic family is unsupported.

**The collector is heavily saturated.** It reports 10,838,191,536 additional
dropped events, about 72.1% of attempted record events when combined with
retained interpreted and rejection events. This mixes execution observations
and rejection observations. The table is biased toward earlier admitted words;
missing later words may be hot. Consequently the rankings below are observed
lower bounds, not complete profiles, CPU-time shares or predicted speedups.

## Applications with the most recorded activity

| Package | Interpreted attempts, retained increment | Prominent candidates with fallback evidence |
| --- | ---: | --- |
| `com.miHoYo.Yuanshen` | 3,417,166,936 | Double immediate FMOV, CMHS .2D, vector FCVTZS, ADDV, double FCMP, byte ZIP1, MOVI, UMOV |
| `com.tencent.jkchess` | 580,509,410 | FCCMP, vector FCVTZS, FRSQRTE, double FCMP, MOVI, UADDW, SQSHL, FNMUL |
| `tv.danmaku.bili` | 99,669,070 | ADDP, byte LD1, CMEQ forms, UMOV, double FCMP, UMAXP; also syscall/region-boundary observations |
| `com.tencent.mobileqq` | 83,004,766 | LDR literal, byte LD1, UMAXP, CMEQ forms, USHL; also syscall observations |
| `com.google.android.gms` | 21,137,229 | FCVTZU forms, double FCMP, FMOV D immediate, floating narrowing; carry arithmetic needs separate region-context review |

YouTube and several Google services have smaller increments. This list does
not imply the user intentionally opened every background service. Instagram,
Gmail and Twitter have retained final-build profiles but no positive increment
over the matched deployment snapshot in this export.

## Confirmed lowering gaps and priorities

Source review uses `lite_translator/arm64_to_loongarch64/lite_translate_region.cc`.
The relevant dispatch currently only recognizes single-precision scalar FMOV
immediates and FCMP, scalar W-from-S FCVTZS, CMHS .16B, specific MOVI constants,
selected UMOV widths, and full-vector LD1/ST1 .4S shapes. These narrower
implementations do not cover the examples below.

| Missing form / family | Recorded interpreted attempts with fallback evidence | Representative original word and instruction |
| --- | ---: | --- |
| Scalar `FMOV D,#imm` | 273,201,352 | `0x1e6e1001`: `fmov d1, #1.0` |
| `CMHS .2D` | 175,123,004 | `0x6ee23c02`: `cmhs v2.2d, v0.2d, v2.2d` |
| Vector `FCVTZS` forms | 156,540,361 | `0x4ea1b800`: `fcvtzs v0.4s, v0.4s` |
| Double `FCMP` | 126,665,818 | `0x1e602008`: `fcmp d0, #0.0` |
| Integer `ADDV` reduction | 110,685,075 | `0x0e31b800`: `addv b0, v0.8b` |
| `FCCMP` | 90,340,553 | `0x1e34a660`: `fccmp s19, s20, #0, ge` |
| `UMOV X,V.D[lane]` (MOV alias) | 69,622,090 | `0x4e183c0a`: `mov x10, v0.d[1]` |

Other observed candidate families include MOVI (99,800,734 attempts), ZIP1
(84,958,779), FSQRT (61,475,862), FCVT S-from-D (55,842,830), LD1 (53,483,395),
ST2 (36,509,189), LD1R (32,698,434), and ADDP (32,228,173). These are mnemonic
aggregates; existing supported shapes must be excluded when selecting new
lowerings. For example, `0x4cdfa041` loads two .16B vectors and `0x4c402d10`
loads four .2D vectors; neither is the currently recognized .4S form.

Implementation priority should combine cost, frequency and application breadth:

1. Complete scalar double FMOV immediates, general legal MOVI constants, UMOV
   lane widths and ordinary LD1/ST1 vector shapes. This removes repeated
   instruction-level boundaries in games and general libraries.
2. Complete floating comparison/conversion families: FCMP/FCCMP, FCVT S/D,
   vector FCVTZS/FCVTZU, plus CMHS and ADDV. Preserve NaN, exception flags,
   saturation, rounding and inactive lanes; do not infer correctness from a
   single fast host instruction.
3. Extend remaining SIMD permutations, pairwise operations, structure memory
   forms and reciprocal/square-root operations using independent ARM execution
   as the semantic oracle.

The 60 leading example words from the first 20 candidate families round-trip
through mnemonic reassembly to their exact original values. This uses LLVM
tools and is a consistency check, not an independent ISA oracle. An
implementation must still independently verify encodings and semantics.

The monitor also needs a separate improvement: prevent one-time startup words
and operand variations from exhausting storage before later hot code arrives.
Possible changes include an evidence-only discovery mode and bounded heavy
hitter replacement that retains exact original words and separately reports
discarded observations. Increasing table size alone would not establish
complete coverage. No monitor or translator implementation changes were made
as part of this review.

## Evidence

Workspace directory: `logs/fallback-review-20260924-145332/`.

- `snapshot/`: original binary profiles, metadata, full JSON and CSV exports.
- `analyze.py`, `analysis.json`, `analysis.txt`: current-build incremental
  analysis and per-application/family counts.
- `hotspot-encoding-check.s`, `hotspot-encoding-check.txt`: exact-word
  mnemonic round-trip checks.

See [monitor controls and counter definitions](BERBERIS_FALLBACK_MONITOR.md).
