# ARM64-to-LoongArch64 translation optimization roadmap

Date: 2026-09-19; implementation update 2026-09-23. Status: roadmap; a first experimental foundation slice is
implemented and its Native Bridge library is deployed to the local device,
with IR explicitly enabled in Waydroid startup configuration. IR remains off
by default in the product; hot observations remain disabled on the device.
The larger milestones below remain incomplete. See
[BERBERIS_JIT_FOUNDATION.md](BERBERIS_JIT_FOUNDATION.md) for exact scope and
validation. The user reports improved loading; a controlled application
measurement has not yet quantified the benefit.

The next implementation slice now has direct usage analysis for the existing
IR subset, mixed-region spans and eight compiler-generated ARM64 workloads.
It passes 246 device tests and paired performance checks; the library is now
deployed with IR enabled. Full images are built but not deployed. See
[BERBERIS_GENERAL_IR.md](BERBERIS_GENERAL_IR.md)
for measured benefits, compilation tradeoffs and remaining coverage limits.

The September 20 candidate adds register arithmetic/bitwise/shift IR, direct
analysis for audited legacy integer families, and preservation of loop cache
eligibility after folding. It passes 253 device tests, 34 paired execution
controls and eight general steady-state workload gates. The library is now
deployed with IR enabled; post-deployment tests and eight installed-library
checksum checks pass. Full images are built but not deployed. Existing
pure/mixed/SIMD compilation costs and
one first-invocation regression remain explicit tradeoffs. See
[BERBERIS_INTEGER_IR_20260920.md](BERBERIS_INTEGER_IR_20260920.md). Address/memory
IR, richer control flow, reusable profiles/code and application-wide latency
validation remain future work.

A subsequent September 20 slice now optimizes actual Lite execution costs:
flags (with short subtraction branches retained), immediate arithmetic scheduling,
cached-source indexed addresses and multiply lowering. It passes 258 device
tests, 34 paired controls and eight general workload gates, with clear steady
improvements in six families. First-invocation time is essentially unchanged.
Full images are built; this slice is now included in the deployed LBT library
described below. The implementation and rejected
performance regressions are in
[BERBERIS_HOT_LOOPS_20260920.md](BERBERIS_HOT_LOOPS_20260920.md). It adds neither
memory IR nor deferred state, persistent code, AOT or application-specific policy.

A further September 20 candidate adds LBT arithmetic flags, with immediate
architectural write-through, subtraction C conversion and feature-gated software
fallback. It passes 260 device tests, 34 paired microbenchmark gates and eight
general workload gates against the hot-loop candidate. The library is deployed
with IR enabled and LBT enabled by default on supported hardware. Post-deployment
260-test correctness, eight installed-library checksum checks and an LBT-off
control pass. Complete images are built but not deployed. See
[BERBERIS_LBT_FLAGS_20260920.md](BERBERIS_LBT_FLAGS_20260920.md).
A subsequent candidate now implements adjacent hardware-condition reuse in
mapped regions, with explicit carry convention and entry/merge invalidation,
plus vector USRA/UADDLV fallback removal. It passes 267 device tests and the
documented microbenchmark/workload gates; these changes are now included in
the deployed memory/CFG library below. Complete images are built but not deployed. See
[BERBERIS_SIMD_LBT_CONDITIONS_20260920.md](BERBERIS_SIMD_LBT_CONDITIONS_20260920.md).
A further candidate now extends flag reuse through audited pure integer spans
and implements cost-gated branchless select/alias forms. It passes 270 device
tests, 43 paired execution controls and eight workload gates; these changes are
now included in the deployed memory/CFG library below. Complete images are
built but not deployed. Rejected predictable-condition regressions and
exact final scope are documented in
[BERBERIS_CONDITION_SPANS_20260920.md](BERBERIS_CONDITION_SPANS_20260920.md).
A further candidate now adds ordinary integer memory IR, known address/store
operands, consecutive effective-address reuse and conditional forward linking
inside analyzed mapped regions. It passes 282 device tests, 1,404 independent
encoding checks, component/combined performance controls and eight workload
gates, plus 80 runtime-switch checks. The library is now deployed with all three
switches enabled; 282 post-deployment tests, eight installed-library workload
checks and five independent disable controls pass. Full images are built but not deployed.
Dense-store regressions and an unchanged-code timing outlier are documented in
[BERBERIS_MEMORY_CFG_20260920.md](BERBERIS_MEMORY_CFG_20260920.md). Complete
workloads remain mostly unchanged despite targeted execution/compilation wins.
Unconditional forward expansion, cross-join data flow, broader memory coverage,
floating conversions and persistent code/AOT remain future work.

The September 21 candidate addresses interpreter-heavy SIMD/crypto/bit
families observed in Geekbench. AES, SHA-1/SHA-256 and additional integer
SIMD/unary operations now have direct JIT lowering. It passes 417 device tests,
independent dual-assembler/QEMU checks, 49 paired execution/size controls and
eight general workload gates. The library is now **deployed**; 417 post-deployment
tests, eight installed-library workloads and 7,800 independent ARM64 result
comparisons pass. Full images were not rebuilt. Crypto code expansion and remaining SIMD
compilation overhead are explicit tradeoffs; application-wide improvement has
not been measured. See
[BERBERIS_CRYPTO_SIMD_20260921.md](BERBERIS_CRYPTO_SIMD_20260921.md).

The September 23 candidate implements an opt-in first slice of M3: persistent
optimized machine-code records for immutable file-backed regions, symbolic
relocations, recovery restoration and validation through the existing install
path. It passes 440 device tests including a dedicated fresh-exec fixture;
49 paired cache-disabled controls generate identical bytes. Isolated generic
workloads demonstrate actual shared-library cache hits. The library is now
**deployed with persistence enabled**; 440 post-deployment tests and eight
installed-library checksum/cache-hit checks pass. The product default remains
off. First-use validation and
background writes have costs; game coverage, frame-time benefit and a 16 KiB
host remain unvalidated. This does not implement background compilation or AOT.
See [BERBERIS_PERSISTENT_CODE_CACHE_20260923.md](BERBERIS_PERSISTENT_CODE_CACHE_20260923.md).

A second September 23 M3 slice is **deployed with persistence enabled**. It separates
configurable disk/resident budgets, adds per-record compression and asynchronous
demand reads, and prewarms existing machine-code records using bounded history.
It passes 457 distinct device cases and eight matched-mode workload comparisons
against the prior v1 library. Post-deployment 457-case validation and eight
installed-library checksum/cache-hit checks pass. Disk quota 128 MiB, resident
budget 16 MiB and history prewarming are persisted. Instagram boot receivers
also logged a previously observed setjmp-checksum signature; its cause has not
been isolated and this is not a cross-application crash-free pass.
This prepares cached code; it does not perform the new
background compilation described in M5. Game frame-time acceptance remains open.
See [BERBERIS_PERSISTENT_CACHE_V2_20260923.md](BERBERIS_PERSISTENT_CACHE_V2_20260923.md).

The user clarified that the primary objective is broad benefit across ARM64
applications, rather than optimizing for one game. 金铲铲之战 match loading is
one application regression scenario, not the workload that determines opcode
coverage, compilation policy or release acceptance. Preserve the existing
Android application compatibility fixes and validate both startup and sustained
execution. This plan concerns Berberis native-code translation; ART compilation
and GPU shader caches are separate systems.

The recommended direction is a fast baseline translator plus a small optimizing
IR tier, complemented by persistent profiles, relocatable code caching, and
eventually profile-guided ahead-of-time translation. These solve different
costs. A disk cache reduces repeated compilation and warm-up; better generated
code reduces execution cost, including when the cache is already warm.

## Cross-application priorities after the first IR deployment

The priorities below remain the implementation and validation plan. The initial
direct-analysis, mixed-span and eight-kernel workload slice is now implemented;
broader instruction and real-application coverage remains outstanding.

1. Remove duplicated compilation work. Derive register reads, writes and operand
   roles directly from validated decoded/IR records, starting with the existing
   IR subset and then expanding common instruction families. Replace analysis
   through throwaway machine-code emission only where the new analysis matches
   the current exact usage semantics, including source-aware selection, loop
   entries and SP/ZR distinctions. Keep the current analyzer for other regions.
2. Broaden execution improvements. Allow eligible integer sequences within
   mixed regions to use IR alongside Lite lowering. Explicitly handle temporary
   clobbers, alternate entries and state effects; clear propagated facts at
   unaudited boundaries. Extend register arithmetic, logical operations and
   shifts before adding addressing/memory and richer control flow. Choose
   coverage using several workload families, retaining profitability gates and
   write-through architectural updates.
3. Measure compilation policy across cold and hot code. Count unsuccessful IR
   attempts and repeated upgrades as well as successful optimizations. Evaluate
   promotion thresholds against startup latency, sustained execution, compile
   CPU and code size. Do not enable an optimization simply because a package
   name matches a favored application. Background compilation still requires
   the generation/publication contracts in M1/M4.
4. Prioritize reusable profiles and relocatable caching when repeated compile
   cost is significant across the workload matrix. Persistent code must meet
   M3's identity, relocation, invalidation and ownership requirements; AOT comes
   after that loader is reliable. Persistent observations alone are not a code
   cache or evidence of a startup improvement.

Use deterministic workloads that exercise common translated native code, with
fixed inputs and result checks. Expand the existing instruction microbenchmarks
with the following proposed workload families; these are coverage targets, not
assumptions that particular libraries already exist in the test environment:

| Workload family | Main costs to cover |
| --- | --- |
| Parsing, hashing, compression/decompression, allocation and memory traversal | Integer/address operations, branches, loads/stores, library and syscall boundaries |
| Numerical loops and vector processing | Integer SIMD, floating-point semantics, lane/width handling and register pressure |
| Calls, returns, indirect dispatch, JNI callbacks and synchronization | Region transitions, helpers, callback ABI and multi-thread behavior |
| Several real application types: game engines, media and ordinary app native libraries | Cold startup, interactive work, sustained throughput and end-to-end compatibility |

Keep cold-process, warmed-process and repeated-operation measurements separate.
Measure latency/throughput together with translation CPU, generated bytes and
peak/steady memory. Weight workload families explicitly so many similar integer
cases cannot outweigh a regression in another family. Report each case as well
as any normalized aggregate; an aggregate gain cannot waive a confirmed
material regression. A claim of broad benefit needs gains across independent
families and representative applications, not merely new synthetic IR cases.
Retain independent instruction-semantics checks: two paths sharing the same
decoder are not sufficient evidence that an encoding was interpreted correctly.

## Evidence and current implementation

Source paths in this document are relative to
`frameworks/libs/binary_translation/` in the active Android tree.

| Area | Current implementation | Consequence for the plan |
| --- | --- | --- |
| Tiering | `runtime/arm64/translator_loongarch64.cc`: cold interpretation, baseline Lite compilation, then register-mapped Lite recompilation | Retain a cheap working path while introducing the optimizing tier incrementally |
| Defaults | Cold threshold 4, hot upgrade threshold 1000, region limit 64 guest instructions | These are policy defaults, not measured optimal values for every application |
| Analysis | `lite_translator/arm64_to_loongarch64/lite_translate_region.cc`: the candidate derives IR and audited legacy integer effects directly, retaining the emitting analyzer for other effects | Broaden validated effect metadata incrementally; preflight and mixed analysis still have measurable compilation cost |
| Control flow | Internal backward edges and generated-code dispatch between regions already exist; forward edges generally leave the region | Measure remaining exits before proposing block linking as if it were absent |
| State | GPR and audited SIMD caches write through to `ThreadState` | Removing architectural stores requires a new, proven recovery contract |
| Backend infrastructure | `backend/common/` has MachineIR, lifetime analysis and linear-scan allocation; the implemented backend/build wiring is primarily x86 | Audit reuse, then add LoongArch instruction definitions/emission; this is not a build-switch-only port |
| Translation cache | `runtime_primitives/translation_cache.cc` indexes current-process guest addresses; the September 23 candidate adds `runtime/arm64/persistent_code_cache.cc` | Opt-in disk records can populate this cache after identity, relocation and invalidation checks; enabled on the local device, off by default in the product |
| Relocations | `MachineCode` now optionally records guest, helper/data, dispatch and counter references alongside recovery offsets | The candidate rebinds recognized references per process; future address-folding changes must preserve provenance |
| Invalidation | `runtime/translator.cc` flushes guest execution when a range actually invalidated executable entries | More precise invalidation needs thread/code lifetime handling, not just a smaller address search |
| Code storage | `runtime_primitives/include/berberis/runtime_primitives/code_pool.h` uses arenas and retains detached regions | Long sessions, upgrades and invalidations need memory accounting before introducing eviction |
| Profiling | `runtime_primitives/profiler_interface.cc` already writes perf maps | Extend existing instrumentation rather than add continuous per-instruction logging |

The [2026-09-13 loading capture](BERBERIS_STACK_MEMORY.md) lasted 228.368 s,
with 197.26 s of main-thread CPU time. Generated code accounted for 81.24% of
main-thread user-cycle samples. Earlier [region analysis](BERBERIS_DEMAND_WIDTH.md)
also highlighted state accesses and register initialization. These are historical
samples, not a profile of the current 2026-09-19 binary. Sampled instruction
locations are not execution counts or directly removable time. In particular,
the unclassified remainder is not a measurement of compilation time.

The same September 13 report records rejected cross-region SP and layout
experiments, including control regressions around 30%. Reintroducing those
changes under a new compiler architecture still requires fresh measurements.

## Target architecture

```mermaid
flowchart TD
    G[Guest ARM64 entry] --> C{Validated in-memory or disk code available?}
    C -->|yes| E[Execute LA64 code]
    C -->|no| L[Cold interpreter / fast Lite tier]
    L --> E
    E --> P[Sampled hotness and module-relative profile]
    P --> Q[Budgeted optimization queue]
    Q --> I[Validated decode / semantic IR / LA64 MachineIR]
    I --> V[Version check and atomic code publication]
    V --> E
    V --> D[Persist eligible relocatable code]
    P --> A[Later: offline compilation of stable profiled regions]
    A --> D
```

The new IR tier should gradually replace the current mapped Lite upgrade for
supported regions. Existing Lite code remains the fallback. An optimizer failure,
queue limit, stale profile or bad cache entry must not prevent execution.

## Milestones and acceptance gates

| Milestone | Deliverable | Dependencies | Completion evidence |
| --- | --- | --- | --- |
| M0: measure costs | Per-stage compilation timing, execution profiles and repeatable cross-application workload matrix | Current baseline | Compilation, execution, interpretation, dispatch, helpers and off-CPU waits are distinguishable; profiler overhead measured |
| M1: shared foundations | Validated decoded instructions, guest-PC/effect metadata, module-relative profiles and compilation generation IDs | M0 | Existing lowering remains equivalent; stale work/profile rejection and encoding tests pass |
| M2: small optimizing tier | Integer/address/control-flow IR, LA64 lowering and audited allocation; retain write-through | M1 | Current full suite plus differential tests pass; independent workload families and representative applications improve without unacceptable compile cost or material regressions |
| M3: persistent code MVP | Versioned relocatable code records for stable file-backed regions, loaded on demand | M1 plus relocation/publication work; does not require all of M2 | Cache hits across fresh processes/ASLR; exact misses on changes; measured net loading benefit after validation/I/O cost |
| M4: hotter control flow | Profile-selected multi-block regions, selective branch fast paths and background optimized compilation | M2 plus safe publication/invalidation | Reduced relevant dispatch/reload costs; no unexplained control regressions or starvation |
| M5: selective AOT | Compile previously observed stable regions outside the foreground loading path | M3 plus mature profiles/compiler | Warm-start benefit beyond on-demand caching with bounded storage and background work |

M2 is the main execution-quality investment. M3 may move ahead of it if M0
shows that repeated foreground compilation is a substantial loading cost.
Persistent profiles can ship much earlier than machine-code persistence.
These are scope/dependency estimates, not calendar commitments or promised
percentage speedups.

### M0: establish a current baseline

- Time decode, usage analysis, code emission, installation, upgrade and lock
  waiting separately. Distinguish original Lite compilation from an upgrade.
- Record regions, executed hot regions, generated bytes, fallback families,
  invalidations, repeat compilation and code-pool resident/retired bytes. Use
  sampling or thread-local counters; aggregate away from the hot path.
- Attribute application time to modules and threads. Separate generated code,
  native helpers/JNI/syscalls, interpreter, compilation and off-CPU waits.
  Do not add overlapping CPU samples and wall times as independent costs.
- Keep generated code identity and relevant bytes with profiling records so a
  later code snapshot is not silently assumed to match an earlier sample.
- Distinguish a fresh process without a translation cache, a fresh process
  with a cache, and another match in the same process. Track asset/page-cache
  state, network downloads, shader work, background load and CPU affinity.

If compilation represented only 5% of loading wall time, eliminating that
compilation alone could save at most that 5%, before cache overhead. This is
an illustrative bound, not a measurement; warm-up and code-quality benefits
need separate accounting.

### M1: decode once and record reusable facts

Introduce an explicit decoded instruction record containing the opcode family,
operand roles, widths, lane information, immediate values, guest PC, and effects
on flags, memory, exceptions and control flow. Audit the existing ARM64 decoder
and semantics-player interfaces before inventing a parallel opcode taxonomy.
Initially adapt a narrow integer/addressing subset and compare its output with
the current Lite implementation. Extend incrementally.

The record supports both the fast emitter and IR construction. It can replace
the mapped tier's analysis-by-emitting-throwaway-code. It also prevents a new
IR frontend from becoming another collection of inconsistent raw mask tests.
IR alone does not fix decoding: test legal variants and reserved encodings,
register aliasing, W/X zero extension, SP versus ZR, and SIMD lane boundaries.
Use the interpreter for differential coverage, plus independent arithmetic
expectations and ARM64 hardware reference cases where available; shared decoder
agreement is not an independent oracle.

Persist profile hints keyed by guest module content identity and relative PC,
with application/version scope and bounded counts. Do not persist absolute
addresses, thread pointers or a module path as its sole identity. Hints may
prioritize compilation or bypass repeated hotness discovery, but cannot grant
execute permission or substitute for source validation. Profile loading must
not eagerly compile every previously observed region on the UI thread.

### M2: optimize hot regions with a compact IR

Use a typed guest-semantic representation followed by LA64 MachineIR. Each guest
operation carries its PC and explicit state/memory/exception effects. Start with
block-local values and grow control-flow analysis only as needed. Reuse existing
common IR/allocation utilities where their assumptions fit, and implement/test
LA64-specific register classes, clobbers, spills and instruction emission.

First optimizations are constant propagation, temporary copy elimination,
known-width simplification, effective-address folding, common pure expressions,
and better register selection. Keep architectural state commits observable.
The first acceptance slice is integer, stack addressing and conditional control
flow across native workload families, including Unity/IL2CPP as one case;
strict FP and SIMD enter after that slice is stable.

Do not enable ordinary compiler fast-math or assume host and ARM NaN, signed-zero,
rounding, FPSR and exception behavior coincide. Memory barriers, atomics,
exclusive monitors, TBI and fault/writeback ordering are semantic operations,
not opportunities for unrestricted instruction reordering.

The ABI must preserve `r21`, `$tp`, the runtime's `$s8` use and the existing
`$s0`–`$s6` / `$vr4`–`$vr8` reservations unless a separately audited generated-code
ABI is introduced. A general allocator cannot silently claim those registers.

Keep LLVM as an optional later comparison for very hot/offline regions. A custom
small tier fits the current low-latency emitter and state contracts. LLVM ORC
offers concurrent compilation and object linking, but those APIs do not provide
ARM64 binary semantics, guest signal recovery, or prove our Android/LoongArch
JIT-linking configuration works. An LLVM experiment needs an explicit compile-
latency, memory and execution-quality comparison before adoption.
[LLVM ORC documentation](https://llvm.org/docs/ORCv2.html)

### M3: persist executable translations safely across processes

The September 23 implementation is the first validated 4 KiB-device slice of
this milestone, described in the linked cache report above. Wider application
coverage, a second host page size and game frame-time acceptance remain open; the
requirements below continue to govern extensions.

Implement a relocatable code record, not a dump of `TranslationCache` or the
live code pool. Existing LA64 code can embed guest PCs, helper addresses,
dispatch-slot pointers and counter addresses. All such references need symbolic
relocations or a per-process binding table. Counters and dispatch entries are
created for the new process; recovery metadata is rebuilt for the installed
host addresses.

Initial eligibility is narrow: observed, stable, read-only file-backed ARM64
code with a validated module identity. Exclude anonymous generated code,
writable/decrypted/self-modifying mappings and unresolved text relocations in
the MVP. Such code continues through ordinary JIT. If eligible coverage is low
for the actual game's hot code, reassess the feature before expanding it.

Cache identity includes guest content hash and relative region/range, translator
semantic version, codegen options, generated-code/ThreadState/helper ABI version,
host ISA features and page-size/memory-model assumptions. Include any execution
state specialized by compilation, or keep it dynamic. Build IDs help indexing
but are not the only validation of live source bytes.

Loading is lazy and bounded. Validate source mappings, bytes and dependencies,
apply only recognized relocations, install through the existing executable-memory
path, register recovery/profiling metadata, then publish. Content validation at
load time does not replace ongoing invalidation when code or permissions change.
Keep per-app ownership, bounded entry lengths, checksums, atomic file replacement
and size quotas. A truncated, incompatible or corrupt record is a cache miss.

Required cases include randomized guest/host addresses, app updates, translator
updates, unsupported host features, both relevant host page-size configurations,
fork, dlclose/remap, source modification, concurrent installs/invalidation and
cache-file corruption. Reusing code after a process restart must not reuse a
counter pointer or stale native function address.

### M4: improve region boundaries and move expensive work off the caller

Use branch profiles to form bounded multi-block regions and improve layout.
Increase region size only when execution coverage and code-size data justify it;
raising the default from 64 to 256 is not itself a control-flow optimization.
Reuse register values across verified internal edges while retaining the current
state-write contract. Forward edges require proper dominance/liveness handling.

Direct branch patching or a small indirect-branch cache can be measured against
the existing generated-code lookup. Introduce incoming-edge invalidation and
code-lifetime rules before bypassing that lookup. QEMU provides a useful design
reference for linking, unlinking on invalidation and exception-PC mapping; its
page restrictions should not be copied without examining our mapping model.
[QEMU translator internals](https://www.qemu.org/docs/master/devel/tcg.html)

Expensive upgrades can run in a bounded worker queue while the caller continues
using valid baseline code. Begin conservatively with one worker and a CPU/memory
budget. Capture immutable source plus dependency/generation identities, recheck
before publishing, and discard stale work. Respect fork/zygote lifecycle, guest
permission changes and code modification. Installing concurrently is not merely
moving `TranslateRegion()` onto a thread.

Code-pool accounting precedes eviction. Retirement requires proof that no guest
thread, recovery handler or linked branch can still reference the old code;
use a defined quiescence/epoch scheme rather than immediately freeing it.
Reduce global invalidation pauses only when measurements show them in the
target workload and the thread-recovery protocol is preserved.

### M5: profile-guided AOT

Reuse the same compiler, relocation format and loader to compile known stable
regions while the app is idle or from available guest binaries on a build host.
Install as optional cache material, without rewriting the APK or executing the
app's code during compilation. Loading still validates the current application
and resolves per-process dependencies.

Do not begin with whole-APK static translation. Stripped native libraries,
indirect branches, runtime-loaded modules and code decrypted/generated only at
runtime limit discoverable code and inflate work for cold paths. IL2CPP libraries
may already contain AOT-produced ARM64 code, but that does not make their LA64
translation or Unity resource loading automatic. First-ever installs without a
profile keep the interpreter/Lite path; optional prebuilt profiles need exact
version matching.

## Deferred writeback is a separate research gate

IR makes it possible to describe dirty guest state, but does not make delayed
architectural stores safe. Keep the current write-through contract throughout
the initial milestones. Do not repeat the earlier assumption that synchronizing
only at ordinary region exits is sufficient.

Any later proposal must reconstruct all architectural state at arbitrary
observable host PCs, including interrupted instruction sequences, memory faults,
signals, ptrace BRK stops, helper/JNI transitions and generated-code exits.
This requires precise host-PC-to-guest-state maps, recoverable value locations,
and a defined commit model for partial effects. Safepoints alone do not solve
synchronous faults or the existing asynchronous signal contract. A separate
design and targeted fault/signal tests must precede enabling this optimization.

QEMU's exception/state recovery and helper-effect descriptions are useful
references, not evidence that those guarantees already exist here.
[TCG IR and helper effects](https://www.qemu.org/docs/master/devel/tcg-ops.html)

## Complementary work and validation

Continue adding interpreter fallbacks based on sampled cost, not opcode counts
alone. For expensive known library routines, evaluate explicit ABI-correct native
implementations only where semantics and entry boundaries can be verified. The
Instagram decoder work illustrates that avoiding a large translated workload can
matter more than speeding up its translator. Graphics, decompression, resource
I/O and engine synchronization still need their own attribution.

Use the existing [microbenchmark workflow](BERBERIS_MICROBENCH.md) and its 3%
regression gate, with the same harness source and paired measurements. The
current deployed library passes 253 device tests; the first foundation passed 239.
Add meaningful tests for each new contract rather than preserving a fixed count.
Start application comparisons with at least five alternating comparable A/B
pairs where practical; report raw runs, medians, variability and confounders.
Tail-latency claims require enough repetitions to support them.

Each milestone must pass correctness and application compatibility, measure
compile cost and peak/steady memory as well as execution time, and retain an
independent runtime switch/rollback path. Test fresh processes and same-process
repeated operations across workload families. For the game-loading regression
case, keep the user's start/stop markers as that scenario's loading window.
Architecture/ABI/build changes also require the relevant product build before
deployment. A faster synthetic region alone does not establish a faster match
load, and environment-policy exits such as Clash Royale's current check are
tracked separately from translator correctness.

The deployed first slice provides some M0 instrumentation, a narrow M1 decoder
adapter/profile schema, and the restricted integer IR prototype. It does not
complete those milestones. The validated next candidate adds an initial general
workload matrix, direct usage analysis and mixed-region spans. Extend common
register arithmetic/logical/shift coverage with independent semantics tests,
measure compiler costs across more applications, and use that evidence to decide
when to advance persistent code. Eight kernels do not complete the workload or
application acceptance requirements of M0/M2.
