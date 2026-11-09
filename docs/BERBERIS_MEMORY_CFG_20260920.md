# Memory IR, address folding and in-region forward edges

Date: 2026-09-20. Implemented and validated; **library deployed at 22:59**,
with post-deployment validation completed at 23:00 (UTC+08:00). Complete images
are built but not deployed. The comparison baseline is the previous,
separately undeployed condition-span candidate `a6637217…`. The live device now
uses `83f57f2e…`, including the preceding SIMD and condition-span changes.
The implementation/performance tests below used private libraries before
deployment. All policies are independent of package names.

## Implementation

Three changes share decoded instruction/effect information and can be disabled
separately:

1. **Ordinary integer memory IR.** Unsigned-immediate, unscaled-immediate and
   register-offset loads/stores become typed nodes. Loads invalidate their GPR
   destination; stores preserve known GPR values. SP, ZR, widths, signed loads
   and UXTW/LSL/SXTW/SXTX remain distinct. Direct usage analysis agrees byte for
   byte with the independent emitting analyzer. Pair, writeback, SIMD, atomic,
   exclusive, tag, prefetch and unaudited forms retain their existing Lite paths
   and terminate IR facts.
2. **Address and operand folding.** Known indices are extended/scaled before
   addition; known bases produce absolute effective addresses. Unsigned
   architectural wraparound precedes stripping the top byte. Identical
   consecutive effective addresses may reuse `t0`; source-register replacement,
   non-memory lowering and alternate entries invalidate that fact. Known store
   values are used only when materialization costs one host instruction, with
   the access width preserved. No loads or stores are eliminated, forwarded or
   reordered, and every access retains its own recovery PC.
3. **Conditional forward edges inside a mapped region.** CBZ/CBNZ, TBZ/TBNZ and
   B.cond can branch to a label within the successfully analyzed prefix. Targets
   at/outside its end, after a terminating instruction or beyond an unsupported
   instruction remain exits. All mapped GPRs are loaded at region entry when a
   local forward edge exists, including write-first registers: skipped linear
   definitions cannot leave stale cached values. IR/address/temporary/LBT facts
   are invalidated at joins. Existing backward-edge signal checks and hotness
   counters remain intact. Region limits and code invalidation ownership are
   unchanged.

Architectural GPR, SIMD, SP and NZCV writes still commit to ThreadState. There
is no deferred writeback, new host register allocation, memory alias speculation,
IR propagation across joins, unconditional forward-region expansion, persistent
code cache or AOT in this slice. This is bounded forward linking, not a complete
SSA/CFG optimizer.

Runtime switches (read at process initialization, default enabled):

| Environment | Android property | Additional gate |
| --- | --- | --- |
| `BERBERIS_MEMORY_IR` | `berberis.memory_ir` | Existing integer IR enabled in the hot tier |
| `BERBERIS_ADDRESS_FOLDING` | `berberis.address_folding` | Memory IR |
| `BERBERIS_FORWARD_LINKS` | `berberis.forward_links` | Hot mapped tier, within-region linking enabled |

Set a switch to `0` to disable it. The standalone microbenchmark accepts
`--no-memory-ir`, `--no-address-folding` and `--no-forward-links`, alongside
`--integer-ir`. The public translation parameter defaults forward linking off;
the runtime and benchmark explicitly opt in. The existing product default for
`berberis.integer_ir` is unchanged.

## Rejected regressions and measured cost limits

Unrestricted constant replacement across memory made the dense-store control
17.94% slower despite reducing code size. Using known store values reduced size
further but still regressed 17.35%. Those results remain in `targeted-first/`
and `targeted-store-values/`; they were not discarded. The first forward-control
harness also lacked the final dispatch destination when linking was off and
failed its completion check. Its end entry was fixed before accepting timings.

The accepted policy preserves cross-memory facts for addressing and stores,
but retains cheap immediate arithmetic when its constant input was established
before the memory boundary. Pure arithmetic span folding is unchanged. Large
store constants retain register sources. The final dense-store control is
approximately unchanged; code size alone is not used as an execution-cost model.
The experiments identify the problematic transformation, not a complete
microarchitectural explanation for the LA664 scheduling difference.

## Correctness and build validation

- **282/282 device tests**, including 12 new memory/forward-edge tests with
  parameterized switch, mapping, width, signedness, alias, SP/ZR, LBT and flag
  combinations. Both operand/effect implementations emit matching code.
- Independent value/memory oracles and interpreter comparisons; known-address
  wraparound, tagged addresses, negative indices and large/partial store values.
- Actual read-only-page store faults after a forward join/address reuse verify
  committed state and the exact faulting guest PC. Combined forward/backward
  loops preserve pending-signal exits. Unsupported-prefix retries do not bind
  untranslated labels.
- **1,404** valid memory encodings independently assembled with LLVM. This is
  encoding/oracle validation, not execution on an independent ARM64 processor.
- The repository microbenchmark runner passes its complete 282-test suite and
  collects all 23 standard JSON/perf cases. The dedicated matrix below enables
  integer IR and covers 49 cases.
- **80** private runtime workload/configuration checks pass: eight workloads
  across all eight switch combinations, plus LBT-off and integer-IR-off controls.
  The host boot ID is unchanged, Android reports boot completed, the installed
  library remains `16d35692…`, and the Android crash buffer is empty.
- Library, tests and benchmark build; `m -j8 systemimage vendorimage` succeeds.
  EROFS extraction and read-only ext filesystem checks pass; the embedded
  library hash matches the standalone candidate.

## Paired performance

On the Loongson 3A6000/LA664 device, kernel 7.1.13-aosc-main-4k, 4 KiB pages,
CPU 0. The 49-case matrix alternates all three switches off/on in the same
binary for nine pairs, 3,000,000 executions and 500 repeated compilations.
Existing optimizations and integer IR remain enabled. Negative percentages mean
less time. Selected results:

| Control | Execution | Compilation | Code bytes, off → on |
| --- | ---: | ---: | ---: |
| `forward_regions` | -63.20% | not measured | 3840 → 3008 |
| `immediate_memory` | -10.05% | +2.74% | 2460 → 2396 |
| `stack_read` | -11.17% | +2.23% | 2460 → 2396 |
| `memory_index_constant` | -3.21% | -32.68% | 1884 → 1756 |
| `memory_address_repeat` | -0.05% | -36.36% | 2588 → 2084 |
| `memory_ir_spans` | -0.26% | -36.55% | 1376 → 1372 |
| `memory_address_live` | -0.04% | -30.21% | 2588 → 2588 |
| `memory_store_large` | +0.12% | -34.99% | 1564 → 1564 |
| `ir_mixed_memory` | -1.16% | -37.73% | 1884 → 1884 |
| `hash_loop` | -2.89% | -2.17% | 292 → 288 |

All changed-code controls pass the pre-existing 3% execution threshold. The
initial matrix has **48/49 passing**, with one unchanged SIMD control
(`simd_fmax4s`) at +3.18%. A dedicated tool proves byte-identical generated code
for both settings. A longer, 15-pair/15,000,000-iteration follow-up reports
-0.41% for that control and +0.48% for `simd_cmtst32`; no generated-code slowdown
was reproduced. The initial failure, all raw samples and identity check remain
in the evidence directory. No source change was made to force that retest.
Compilation changes in the initial matrix range from -37.73% to +2.74%.

Individual component checks also pass: memory IR is measured with address and
forward switches held on; address folding with memory/forward held on; forward
linking with memory/address held on. There are seven alternating pairs in each
control. See `component-memory/`, `component-address/`, `component-forward/`.

The forward benchmark installs the same real cache destinations in both modes,
checks completion/checksum, and counts actually executed guest instructions.
Both modes return from the same end entry. It measures region transition costs,
not application loading time. Address reuse can reduce code size without
improving a load/store-throughput-limited microbenchmark.

## Complete compiler-generated workloads

Nine alternating baseline/candidate library pairs, 1,100 warm-up calls and
2,000 timed calls. The libraries are private runner overrides, with IR on,
default thresholds, CPU 0, profiling and hot journaling off. Independent native
and Python reference checksums pass for every sample.

| Workload | Steady time | First call |
| --- | ---: | ---: |
| `decimal_parse` | +0.76% | -0.42% |
| `hash_bytes` | +0.83% | +0.14% |
| `rle_expand` | -1.26% | +1.10% |
| `pointer_chase` | +0.14% | -0.70% |
| `vector_mix` | +0.02% | +1.53% |
| `float_dot` | +0.01% | -0.74% |
| `indirect_calls` | +0.05% | +0.13% |
| `atomic_update` | -0.19% | +0.09% |

All eight steady-state gates pass. These complete workloads are mostly
unchanged, despite larger benefits in targeted memory/branch/compilation cases.
First-call changes are reported separately, without a universal 3% gate.
Application loading/frame-rate effects remain unmeasured for this candidate.

## Artifacts and evidence

All five artifacts are under `lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/`.

| Artifact | SHA-256 |
| --- | --- |
| library | `83f57f2e657651280132c10a0a3f69e13ea16e3fbb0b7d65f26d6baf69d0fe99` |
| tests | `c021344c7f62ef15965c54716c33d17f6f96e5924ed583d0216ee9a7cbc4357a` |
| microbench | `643f78fa13b9a7b1bd78a1cdb88cd9af1a12c0256ce1f1167390eedbcd0c7c7b` |
| system | `76ecac3d4ed1cf64dc9524fffea4268dad5e6dae41771d2136641fb09a608f80` |
| vendor | `6736e5546a4fc317757e6d542ebd75298f9f25c939f0c435eadefbda88ecddfe` |

Evidence: `logs/jit-memory-cfg-20260920/`. It contains the previous candidate
library and dirty-source snapshot, source delta/hashes, independent encoding
fixtures, correctness logs, rejected experiments, paired/component/complete
workload samples, code identity check, standard-run perf records, build logs,
and image verification. Twenty-nine pre-existing dirty source files are
unchanged; seven existing files and two new files implement this slice.

## Library deployment

The user-authorized deployment replaced only the library overlay at
`/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so`, then
restarted Waydroid and its graphical session as `noctis`. The previous
`16d35692…` library is preserved at:

```text
/var/lib/waydroid/deploy-backups/20260920-225900-jit-memory-cfg/libberberis_arm64.so
```

Post-deployment verification passes **282/282 tests** and **13 installed-library
runtime checks**: all eight workload checksums, plus independent LBT-off,
integer-IR-off, memory-IR-off, address-folding-off and forward-linking-off
controls on `decimal_parse`. These runs have no private library override.
The linker resolves the runner's library to `/system/lib64/libberberis_arm64.so`,
and the restarted zygote maps the installed library without stale/deleted
mappings. Per-process compilation records show actual hot IR execution; the
IR-off control reports zero IR regions/spans.

`berberis.integer_ir=1` is retained. The three new switches, LBT flag spans and
branchless selection use their enabled defaults; no zygote environment override
disables them. Both required LBT HWCAP bits are present. Global profiling and
hot journaling remain off. Android reports `sys.boot_completed=1`, LXC and the
user session are running, and the crash buffer is empty. The host retains boot
ID `5fe1fb17-c963-4dc9-b8c6-620d61fd3c84` and 4 KiB pages.

Deployment evidence and an exact-backup rollback script are under
`logs/jit-memory-cfg-20260920/deploy-20260920-225900/`. Application data, startup
properties and full images were retained. No commit or push was performed.
