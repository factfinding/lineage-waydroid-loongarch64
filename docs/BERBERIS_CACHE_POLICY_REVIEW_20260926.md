# CPU persistent-cache reuse review — 2026-09-26

This is a read-only diagnosis following the 11:04 region-bundle deployment.
No library, property, cache or application state was changed, and the game was
not restarted. Evidence and pinned source downloads:
`logs/jit-cache-policy-review-20260926/`. This does not replace the fallback
profile baseline in `WORKSPACE_HANDOFF.md`.

## Current observations and their limits

Genshin is still the process launched after deployment: Android PID 2705 / host
39920, start ticks 1040107. The mapped inode and SHA match
`e28a61f01d5c0ee003ba8fa5d0e82c6df88067ecffa0154c84e0dbaa2ae7c0a7`, build
`6d5d2958adbd710cb1ceda70781aba3e`. Counter offsets were checked against that
exact ELF's symbol table and `PersistentCodeCache::stats()` disassembly.

Three samples, 11:14:33–11:14:43 CST, span 10.022 seconds. Final values:

| Counter | Cumulative | Sample delta |
| --- | ---: | ---: |
| Successful persistent Load calls | 0 | 0 |
| Counted Load misses | 419,139 | 8,457 |
| Read requests | 16 | 0 |
| Worker disk hits | 5 | 0 |
| Prewarmed records | 0 | 0 |
| Queued writes | 32,118 | 773 |
| Written records | 31,246 | 954 |
| Dropped persistence operations | 28,613 | 2,121 |
| Rejected records | 773 | 5 |
| Resident record bytes | 16,776,842 | 0 |
| Resident records | 4,660 | 0 |
| Missing-JIT fallbacks | 0 | 0 |

The final shard-header snapshot totals 31,262 records / 46,601,241 bytes, all
in the current build namespace. Header/counter observations are individually
consistent reads, not a global atomic snapshot. Writes from other processes
can affect shared shard totals, so disk records need not equal this process's
written count.

**This is the first run with a new library/cache format, not a warm restart
measurement.** Zero prewarm and low reuse are expected while it accumulates a
new cache. It does not demonstrate zero warm reuse after the bundle change.
The old-build warm restart at 10:02 recorded 128 hits / 484,006 misses and zero
new hits over ten seconds; its counts are not directly comparable to this new
build/process/coverage. Successful Load is also not the ratio of all guest
execution served by in-process JIT code: installed entries bypass this API,
and one successful bundle Load can install multiple entries.

## Remaining mechanisms in our implementation

1. `PersistentCodeCache::Load()` checks the resident record table with a
   try-lock. A miss queues a disk read when the Bloom filter indicates possible
   presence, then immediately returns false. `TryLiteTranslateAndInstallRegion`
   immediately compiles after false. Disk reads therefore race compilation.
   A disk hit is not itself an installed-code hit. There is no Pending result,
   retry-before-hot-compilation policy, or completion-driven installation.
2. `ScanAndWarm()` reads/decompresses records into the 16 MiB resident record
   pool. It does not relocate and publish them into TranslationCache at startup.
   It selects recent historical keys, not the first execution order of each
   module. The pool limit is **not** a 16 MiB limit on installed executable JIT
   code. Merely increasing it does not remove the disk/compile race.
3. `Store()` uses the root ticket key. Secondary entry metadata is inside its
   record; there is no persistent index from a secondary PC/file offset to the
   owning bundle. Once a root hits, its available secondary entries are
   published. If execution reaches a secondary entry first, the cache lookup
   cannot generally discover the enclosing record. This is a policy gap in
   the new grouping, not evidence of incorrect execution.
4. Only non-self-profiling (hot) code is persisted. Cold-tier compilation still
   proceeds, and record admission is bounded by try-lock/queue capacity. The
   dropped counter also includes persistence failures; current counters cannot
   distinguish these causes. Do not claim all drops are queue-full events.
5. Keys include the library build ID, CPU/platform/configuration facts and the
   complete analyzed source window; loading also checks file/mapping identity
   and the invalidation epoch. A library deployment intentionally invalidates
   earlier code. Unrelated bytes in a source window can also affect a key; no
   measurement here establishes how often that causes rejection/misses.

Relevant source paths in `frameworks/libs/binary_translation/`:
`runtime/arm64/persistent_code_cache.cc` (Load, QueueRead, ScanAndWarm, Store),
`runtime/arm64/translator_loongarch64.cc` (TryLiteTranslateAndInstallRegion).

## Ryujinx / Ryubing PPTC

The official git site was inaccessible. The source below is a fixed commit of
the sync mirror, not a claim that it contains unavailable upstream changes:
`475615f0431b4995b03c930c5089d20f6f3570e0`.

- [Translator.cs](https://git.h3cjp.net/H3cJP/ryujinx/src/commit/475615f0431b4995b03c930c5089d20f6f3570e0/src/ARMeilleure/Translation/Translator.cs),
  Execute lines 78–90: the first executing thread calls LoadTranslations and
  MakeAndSaveTranslations before its normal guest dispatch loop.
- [Ptc.cs](https://git.h3cjp.net/H3cJP/ryujinx/src/commit/475615f0431b4995b03c930c5089d20f6f3570e0/src/ARMeilleure/Translation/PTC/Ptc.cs),
  lines 584–668: iterate persisted functions, verify guest-code hashes, patch
  references, map machine code, and register callable functions/tables.
  Lines 841–960: obtain profiled but missing functions, translate in parallel,
  register them, join translation workers, then save in a background thread.
- PtcProfiler records eligible static-code entries and their execution mode /
  quality tier, periodically saving the profile (30-second interval). It is
  more than a small LRU selection of recently decoded records.
- Runtime-collected profiles can guide the next launch's compilation even when
  that function did not yet have saved machine code. The documented first-two-
  launches/third-launch benefit is consistent with this staged workflow; it is
  not a guarantee that every code path becomes a hit after three launches.
- File headers check a translator cache version (7031 in this source), host
  feature set, memory mode, OS, architecture and debugging mode; per-function
  source hashes reject changed guest code. Game/process/version selectors
  separate cache ownership. Compatibility checks are not simply removed.

[Official PPTC user guide](https://docs.ryujinx.app/guides/setup-guide/#profiled-persistent-translation-cache)
confirms the profile-based workflow and expected launch warmup.

## RPCS3 PPU and SPU

Pinned official source: `4514ad6216f61ac309f970f29c75fd7d586830dc`.

- [PPUThread.cpp](https://github.com/RPCS3/rpcs3/blob/4514ad6216f61ac309f970f29c75fd7d586830dc/rpcs3/Emu/Cell/PPUThread.cpp#L5554):
  module object names encode code hash, CPU and settings/cache version.
  ppu_initialize checks existing objects; valid ones skip the compile workload.
  Missing objects are compiled in parallel and workers are joined. It then
  loads/links objects, finalizes code and resolves/publishes execution addresses.
  There are explicit compiling, linking and applying phases. This also applies
  when initializing a module loaded after initial boot; not every module is
  necessarily known at the first game-start moment.
- [SPUCommonRecompiler.cpp](https://github.com/RPCS3/rpcs3/blob/4514ad6216f61ac309f970f29c75fd7d586830dc/rpcs3/Emu/Cell/SPUCommonRecompiler.cpp#L750):
  the SPU program cache includes recorded guest words/entry addresses, not just
  host machine code. Initialization can read these programs, reanalyse them
  and build them with parallel workers before completing the cache-build phase.
- [JITLLVM.cpp](https://github.com/RPCS3/rpcs3/blob/4514ad6216f61ac309f970f29c75fd7d586830dc/Utilities/JITLLVM.cpp#L442)
  supplies an additional native object cache to LLVM: getObject synchronously
  loads an existing compressed/uncompressed object; notifyObjectCompiled saves
  an object after actual compilation. Thus “building SPU cache” does not imply
  every native object is recompiled from scratch. Newly encountered SPU code
  still requires runtime handling. These observations concern CPU translation,
  not RSX/GPU shader caches.

Both systems deliberately do more cache validation/installation/preparation
before normal execution. They still have loading cost, memory use, new-code
misses and compatibility invalidation; no equivalent numeric hit rate for them
was measured here.

## Suggested next implementation, not performed by this review

1. Add a module/file-offset index for all bundle entries, retaining source,
   mapping and epoch validation. Any indexed entry should find its bundle.
2. On executable-module mapping, use the saved startup profile to batch-load,
   relocate and publish likely entries, with time/memory budgets appropriate
   for Android. Do not globally block zygote/system service startup or blindly
   compile an entire large ELF.
3. Distinguish Hit / Pending / Missing / Invalid / Contended. Avoid immediately
   duplicating expensive hot compilation for a known in-flight disk record;
   permit bounded baseline execution or a measured short wait, then atomically
   install only if source/epoch remain valid. Time out or compile on real miss.
4. Record startup order and tier/hotness separately from persistence completion,
   so dropped writes do not erase all knowledge of what to prepare next time.
5. Measure avoided compile time, published/reused entry counts, disk-read
   latency and reason-specific misses/drops. Compare identical paths across
   warm restarts with one unchanged build and unchanged budgets.

Keep whole-build invalidation until relocation compatibility is independently
versioned: our host references currently contain library-relative offsets.
Replacing the build ID with a stable version alone would be unsafe when helper
addresses move; stable symbolic helper IDs/resolution would also be needed.
