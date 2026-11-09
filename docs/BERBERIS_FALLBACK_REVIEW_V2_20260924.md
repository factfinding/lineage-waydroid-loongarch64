# Application fallback review after general coverage, 2026-09-24

Collected beginning at 17:04 CST, with fallback monitoring left enabled and
without restarting applications or changing JIT/cache settings. Mounted library:
`59e876bd87c4b7eb6f561849e746a5c322274a815dd1f1ac2948c82b753ca0e0`,
build ID `0ef605aecf6ba78c0ae0f6a2a1c51276`.

## Scope and quality

The export contains 84 retained profiles across translator versions. This
analysis selects 43 profiles from the current build, spanning 16 packages,
and subtracts the deployment's `initial-records` snapshot only when package,
build ID, PID, UID and start timestamp all match. Nine identities match;
12 baseline identities are no longer retained. The four-file-per-app retention
limit can overwrite old processes, so this is a retained increment, not an
exhaustive history. Newly observed identities contribute their retained
cumulative counts. No counter decreased in matched records.

At collection start Android already reported system_server start count 2;
the host boot ID and LXC container PID still match deployment. Thus there was
an intervening framework restart before this review, whose cause was not
investigated here. It can change process/profile retention and background
startup activity. This review did not trigger a restart.

The retained increment contains:

- 83,850,701 interpreted instruction attempts for admitted words.
- 60,806,940 cached-interpreter entries, 13,254 cold entries, and 10,147 JIT
  rejection events. These counters describe different events; do not sum them
  as though they were separate instruction executions.
- 1,299 distinct admitted opcode words with positive counter increments.
- **Zero dropped evidence events** for this build. Maximum observed table
  occupancy is 775 of 65,536 slots.
- 443,380,463 deliberately skipped unadmitted cold/companion observations.
  These are not capacity drops and cannot be treated as missing-JIT executions.

The unfiltered export still includes the previous v1 build's approximately
11.0 billion dropped events. Those are not current-build drops. Compared with
the earlier saturated collector, the current sample has no observed table
overflow; the workloads and observation rules differ, so there is no numerical
before/after performance claim.

Instagram's retained counts include the preceding agent-directed startup
diagnostics, and all package totals can include background services. No claim
is made that the user deliberately opened every package. The export is live,
not an atomic snapshot, and no wall-time or CPU-time sampling was performed.

## Application distribution

| Application/package | Interpreted attempts, retained increment | Main observed families |
| --- | ---: | --- |
| Bilibili (`tv.danmaku.bili`) | 33,051,114 | ADCS, LD1R, byte MLA/NEG, UABD, FCVTZU X, CMEQ, vector ORR immediate |
| Google Play services (`com.google.android.gms`) | 24,503,834 | ADCS, FCVTZU X, vector REV32, SBCS, FCVT S-from-D, PMULL |
| QQ (`com.tencent.mobileqq`) | 20,982,361 | LDR literal, UMAXP, CMEQ, variable USHL, syscalls, CRC32 |
| YouTube (`com.google.android.youtube`) | 2,560,301 | PMULL/PMULL2, scalar SIMD lane MOV, ADCS, FRINTX |
| Gmail (`com.google.android.gm`) | 991,276 | ADCS, SBCS, NGC |
| Facebook (`com.facebook.katana`) | 777,746 | ADCS, CMEQ, SBC/SBCS |

These first three packages account for 93.7% of the retained interpreted
attempts. Genshin contributes only 107,703, primarily common comparison/lane
forms; no current-build JKChess profile is retained. This sample therefore
supports general-library priorities, not a game-loading or frame-rate result.

## Confirmed gaps and priority

Current source review refers to
`frameworks/libs/binary_translation/lite_translator/arm64_to_loongarch64/lite_translate_region.cc`
and `decoder/include/berberis/decoder/arm64/memory_accesses.h`.

| Candidate family | Interpreted attempts | Concrete evidence and current limitation |
| --- | ---: | --- |
| ADCS/SBC/SBCS/NGC | 17,793,973 | `0xba0701ad`: `adcs x13,x13,x7`; existing ADC mask fixes both op/S bits, and its lowering does not update NZCV. Subtract-with-carry and flag-setting forms are absent. |
| LDR literal | 9,107,157 | `0x180000e0`: `ldr w0, .+28`; neither ordinary Lite memory dispatch nor MemoryAccess decoder recognizes literal loads. Absolute addresses produced by IR folding do not constitute LDR-literal support. |
| Scalar FCVTZU X | 8,617,421 | `0x9e790028`: `fcvtzu x8,d1`; current scalar lowering only accepts W-from-S. The newly added vector conversion does not cover this scalar encoding. |
| CMEQ | 5,612,122 | `.4H` register and `.8B/.16B` zero forms dominate; current match covers register comparison `.16B` only. |
| Vector REV32 | 5,343,290 | `0x6e200884`: `rev32 v4.16b,v4.16b`; vector REV64 and integer REV support do not cover vector REV32. |
| UMAXP | 3,769,956 | `0x6e31a631`: unsigned pairwise max `.16B`; existing signed `.2S` pairwise lowering is different. |
| LD1R | 3,101,083 | `0x0d40cae2`: `.2S`; `0x0d40c51d`: `.4H`. Existing matcher accepts Q=1 S/D replication only. |
| Scalar FCVT S-from-D | 1,005,154 | `0x1e624000`: `fcvt s0,d0`; current scalar converter covers the opposite widening direction. |

Next priorities should be:

1. Complete carry arithmetic and literal loads with exact NZCV, memory-fault
   recovery and persisted-code relocation checks; complete scalar float/integer
   widths with independent saturation/rounding/exception tests.
2. Generalize common SIMD comparison, replication, permutation and pairwise
   forms: CMEQ/CMHI, REV32, UMAXP/UMINP, LD1R, DUP and narrow-lane LD1/ST1.
3. Cover the broader media/crypto set: byte/halfword MLA and NEG, variable
   USHL/SSHL, UABD, vector ORR/BIC immediate, SQDMULH, UMIN/UMAX,
   PMULL/PMULL2 and CRC32. PMULL/PMULL2 together account for 2,278,170 attempts;
   existing AES/SHA support does not include carry-less polynomial multiply.

SVC contributes 2,606,481 attempts but is a syscall/dispatch transition, not an
ordinary missing arithmetic lowering. Keep that optimization separate.
The counts do not predict CPU savings: instruction cost and dispatch effects
differ, and admitted words may also execute later as interpreter companions.

The newly completed FMOV D immediate, MOVI/MVNI, UMOV, CMHS, ADDV, double FCMP,
FCCMP and vector FCVTZS/FCVTZU do not recur as positive admitted increments in
this export. This is consistent with their coverage being removed from this
observed fallback list; it is not a matched-workload speedup measurement.

Fifty-eight representative words across the top 30 groups were reassembled
with LLVM 20 and matched their original 32-bit words. Literal offsets were
expressed relative to the instruction instead of using synthetic disassembly
addresses. This is a mnemonic consistency check, not an independent ISA or
execution oracle; implementation still requires independent encoding and
semantic validation.

## Evidence

`logs/fallback-review-v2-20260924-170415/` contains the original export,
`analyze.py`, `analysis.json`, `analysis.txt`, and
`hotspot-encoding-check.{s,json}`. Baseline:
`logs/jit-general-coverage-20260924/deploy/initial-records/`.

Monitoring remains `1`; no application, library, image or JIT/cache settings
were changed during this review.
