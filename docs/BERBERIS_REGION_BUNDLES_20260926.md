# LoongArch64 bounded JIT region bundles — 2026-09-26

## Scope

This change groups a hot ARM64 entry, its call continuations, and reachable
in-window direct branch targets into one compilation/allocation/persistent
record. Each included region retains a separately callable prologue and a
TranslationCache entry. The default source window remains 64 instructions;
there are at most 16 entries, 256 source instructions at the configurable hard
limit, and 64 KiB of aggregate generated code (an existing oversized root can
still run but is not persisted). Source holes are not translated. BL/BLR enqueue
the return site, not an arbitrary callee. B, B.cond, CBZ/CBNZ and TBZ/TBNZ enqueue
in-window targets. Indirect targets retain normal dispatch.

This is bounded grouping with independent region entries, not whole-function
SSA or host call-stack continuations. Register caches are reloaded at each
entry and remain write-through. Existing generated dispatch, signal checks,
exception recovery, indirect returns, and ABI register reservations remain in
use. It does not remove every short basic block or every dispatch-table lookup.
A cache-record count now measures bundles and must not be compared directly
with the old basic-region count without also examining entry metadata.

## Implementation and invariants

- `lite_translate_bundle.cc` drives the existing translator with a bounded
  worklist. A failed speculative successor cannot reject a valid root. It can
  retain a successfully translated successor prefix. Root failure preserves the
  existing interpreter/prefix path. Visited ranges and explicit boundaries
  prevent overlapping entries, including backward-discovered source holes.
- `MachineCode::EntryPoint` records guest offset/size and host offset/size.
  Concatenation rebases guest-PC/dispatch-slot references and recovery offsets.
- TranslationCache publishes all available entries under its invalidation
  mutex. An invalidated root discards the entire publication. Optimized bundles
  can replace baseline Lite entries, but preserve wrappers, stops, other
  producers and already optimized entries. Baseline invalidation coverage is
  retained when an upgraded entry is shorter, protecting threads still running
  the old code. Existing stop PCs retain a lock-free fast path.
- `kLiteOptimized` prevents upgraded continuations and persistent hits from
  triggering a redundant gear-up. It also distinguishes them from baseline
  entries during publication. This does not change ThreadState or generated
  call-frame layout.
- The persistent record magic advances to `BLA64JC3`; the surrounding v2 shard
  container remains unchanged. Entry metadata is bounded, aligned, checked for
  overlapping guest spans, contiguous host spans and valid root placement.
  Cache keys include the bundle flag. Build-ID separation prevents reuse of old
  library code; initial application runs populate the new build's cache.
- `BERBERIS_REGION_BUNDLES=0` / `berberis.region_bundles=0` disables grouping for
  newly initialized processes. It defaults on. Restart the application after
  changing the property. `bundle-stats` reports multi-entry units, generated
  entries and entries actually published; skipped occupied slots are not hits.

The change does not fix the separate nonblocking disk lookup/miss race,
16 MiB resident-cache capacity, write-queue pressure, or prewarm ordering.
These still limit cross-start cache reuse.

## Validation

Artifacts are under `logs/jit-region-bundles-20260926/` in the workspace. The
pre-existing dirty source is saved in `before-source/`, with a manifest,
tracked diff and Git status. `task.patch` contains only this task's delta;
`final-source/` and `final-candidate/` pin the modified source and binaries.
No source commit or image release is implied.

Build: `m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests`.
The final device run before deployment passed 3,612 ordinary cases plus the
separate cross-exec case. Two opt-in tests are skipped in the ordinary suite;
they are run separately, not counted as ordinary passes.

The 29 added ordinary cases cover four register/IR modes, BL/BLR continuations,
callee register updates, independent entry invocation, signal exits, direct
and conditional successors, skipped data, backward holes, partial rejection,
window/entry budgets, publication/invalidation races, baseline upgrades,
occupied slots, cache relocation and corrupt entry metadata with valid hashes.
The existing fresh-exec fixture now includes a real BL/RET and its continuation,
as well as FP/helper relocations, at different guest and host addresses. The
warm child must execute correctly, hit the cache and queue zero compilations.

Reproduction:

```sh
python3 lineage-waydroid-loongarch64/scripts/run-berberis-persistent-cache.py \
    --output logs/region-bundles-correctness-new
python3 lineage-waydroid-loongarch64/scripts/run-berberis-region-bundles.py \
    --output logs/region-bundles-calls-new --rounds 5
```

The call workload performs 16 calls per invocation, verifies the arithmetic
result and compares the same binary with grouping off/on, using fresh private
caches and alternating order. It measures thread CPU time. Its result is not
an estimate of game FPS or Genshin's eventual cache size.

Final five-round medians (`final-call-workload/`):

| Measurement | Grouping off | Grouping on |
| --- | ---: | ---: |
| Persistent records written | 18 | 3 |
| Startup thread CPU time (1,200 invocations) | 0.91813 ms | 0.78427 ms |
| Steady thread CPU time (100,000 invocations) | 15.96033 ms | 16.04492 ms |
| Published optimized entries | 18 | 18 |
| Published generated bytes | 1848 | 1848 |

Records decrease 83.3%, startup CPU time decreases 14.58%,
steady CPU time changes +0.53%. No admission drops occurred.
The unchanged code size/entry count is intentional: this revision groups cache
and compilation units while keeping independently callable region bodies.

`native-workloads/` compares the actual previous and candidate Native Bridge
libraries across eight independently checked ARM workloads, six cache/library
configurations and three alternating rounds (144 timed runs). All results are
correct, all eight families demonstrate subsequent-process persistent hits,
and cache-disabled steady time changes range from -0.76% to +0.58%, within the
3% regression gate. These synthetic measurements do not establish game FPS.

## Deployment

Final library SHA-256:
`e28a61f01d5c0ee003ba8fa5d0e82c6df88067ecffa0154c84e0dbaa2ae7c0a7`.
Build ID: `6d5d2958adbd710cb1ceda70781aba3e`.

Deployed at **2026-09-26 11:04:00 CST**, library overlay only. Backup:
`/var/lib/waydroid/deploy-backups/20260926-110358-region-bundles/`.
The previous library (`6cf920ae5ae2...`) and 78 fallback profiles were archived,
downloaded and hash-verified. Original application data, profiles, caches,
images and older backups were retained; no manual cache cleanup was performed.

Post-deployment: 3,612 ordinary device cases and the separate cross-exec case
pass again. The installed library passes all eight independent ARM workload
checksums; eight private monitor profiles contain zero opcode records and zero
drops. The runtime suite is statically linked; the separate installed-library
probe verifies the actual deployed shared library, rather than treating the
suite alone as evidence of its installation.

At 11:08:12 CST, boot=1, session/container RUNNING, zygote 205/system_server 451
map the new inode with no deleted mapping. IR/cache/prewarm/monitor/bundles=1,
disk/resident budgets 128/16 MiB. Host boot ID
`c5164938-ab04-40b3-8368-8cea70f86e84` remained unchanged.
Instagram reproduced its pre-existing setjmp checksum mismatch/SIGILL; the
crash buffer is not empty. No new framework crash was observed in these checks.

Genshin was launched successfully and remained alive as Android PID 2705 /
host PID 39920. Exact-build ELF symbol offsets and mapped-file hash/inode were
verified before reading its counters. At 11:07:21, 3,228 persisted records held
15,060 entries; at 11:08:12, 10,614 records held 53,583 entries. The second
snapshot has 8,097 multi-entry records. Runtime multi-entry units rose from
3,382 to 13,140; generated entries from 20,219 to 81,128; actually published
entries from 12,856 to 51,726. Both JIT fallback counters were zero. These are
per-shard consistent startup observations, not a controlled before/after game
comparison, a disk-cache hit rate, or proof of a higher FPS.

New fallback comparison baseline:
`logs/jit-region-bundles-20260926/deploy/snapshot-postchecks/`.
It contains 30 current-build process profiles / 16 packages, including four
Genshin identities. Dropped=0; recorded actual interpretation=0. Five existing
DC ZVA / BRK / GCS encodings appear as rejections only. Ordinary cold execution
still uses the interpreter (44,302,639 skipped monitor events); this is not a
claim of no interpreter execution. Genshin scene coverage and FPS remain
unmeasured beyond the startup/current execution observed here.

For rollback, stop the graphical session as `noctis`, stop the container,
verify SHA `6cf920ae5ae235f67264cd379bc044a9a0bd38b782ecfadd6b8be00943e08eb1`
of `/var/lib/waydroid/deploy-backups/20260926-110358-region-bundles/libberberis_arm64.so`, restore that exact file to
`/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so`, then
restart the container and the graphical session as `noctis`. Restore monitor
properties, check the mounted hash and boot status. Different build/record
formats rebuild their own caches; do not erase application data.

