# Persistent ARM64-to-LoongArch64 machine-code cache

Date: 2026-09-23. Status: library deployed and persistence enabled on the local
device. The product default remains off. Full images were not rebuilt for this
change; deployment replaced the Native Bridge library overlay.

This report describes the earlier **v1** deployment. The now-deployed
[v2 extension](BERBERIS_PERSISTENT_CACHE_V2_20260923.md) adds configurable disk and
resident budgets, per-record compression, demand reads and historical prewarming.
Its report contains the current library identity, settings and deployment checks.

This implements the first slice of roadmap M3. Previously every process had
to repeat baseline translation and hot-tier optimization. Eligible hot regions
can now save their LoongArch machine code and recovery metadata, and a later
process can relocate and install it without recompiling that region. This is
independent of Android ART and GPU shader caches; it does not require clearing
or rebuilding game shader data.

## Scope and runtime behavior

- Persist optimized hot-tier regions, not every cold region. Existing cold
  interpretation thresholds remain unchanged. At the first ordinary JIT
  attempt, an eligible cache hit can skip both baseline emission and the later
  hot upgrade. Anonymous, writable, decrypted or changed code still uses JIT.
- Accept read-only file-backed ARM64 code, including ordinary `.so` text and
  code mapped directly from an APK at a file offset. “Stable” means the live
  instruction bytes match the immutable backing file and its validated
  identity. It does not mean the whole library is compiled in advance.
- Guest executable mappings can appear as `r--` in host `/proc/self/maps`:
  Berberis strips host `PROT_EXEC` and records guest permission in
  `GuestMapShadow`. Eligibility checks both representations.
- Snapshot and hash the entire analysis window, including instructions after
  a successfully translated prefix. A region key includes translator ELF build
  ID, host ISA capabilities, host/guest page sizes, `ThreadState` layout size,
  guest page offset, code-generation settings and instruction bytes. Validate
  the backing file path, device/inode, size, timestamps and relative offset
  before accepting a hit. An app/library or translator update causes misses.
- Rebind guest PCs, helpers and static data, direct dispatch slots, the
  dispatch table and optional counters. Save offsets rather than process
  addresses, including in unused immediate fields. `ADR`/`ADRP`, `BL` return
  PCs and distant guest exits are covered. The current integer IR treats
  `ADR`/`ADRP` as Lite barriers; tests enforce this provenance contract.
- Restore memory-fault recovery offsets through `MachineCode` and the existing
  executable-memory installation path before translation-cache publication.
  Existing write-through state rules, register reservations and invalidation
  remain in force. Mapping changes expire file proofs and cancel in-flight
  translation transactions.

No new ARM64 opcode lowering or general IR semantics are introduced here.
Future IR transformations that fold PC-derived addresses must extend relocation
provenance before those generated constants can enter persistent records.

## Storage, threading and limits

The default directory is the application's private
`code_cache/berberis-la64`. A background native worker preloads records and
batches writes at lower scheduling priority. Lookup never waits for preloading
or a writer lock; it falls back to compilation. First use of a mapping still
does synchronous source-file identity/byte validation, so a warm disk cache is
not a guarantee of lower first-call latency. Proofs can then be reused until
the mapping/code invalidation epoch changes; live source bytes are compared on
every lookup.

Storage uses 64 shards of at most 256 KiB: **16 MiB per app**, plus one bounded
256 KiB temporary replacement. Eviction is by insertion order within each
shard. The queue is capped at 128 jobs / 2 MiB, plus a batch already being
written; contention or saturation drops cache writes. This does not evict live
code from the existing executable code pool. Resident record data is bounded
by the shards, with additional C++ container and in-flight allocation overhead.

Directories must be owned by the process and private; files are mode 0600,
regular, single-link and opened without following a final symlink. Lengths,
SHA-256 checksums, relocation kinds, patch instructions and recovery offsets
are checked before installation. Atomic replacement keeps interrupted writes
from publishing partial records. A malformed or incompatible shard is a miss.
Checksums detect damage; they are not signatures against an attacker already
able to modify the app's private files/process. SHA-256 uses native Android
`libcrypto`, added as a LoongArch Native Bridge dependency.

Both libc fork and the raw guest clone path quiesce cache-owned file descriptors
so a child cannot retain a parent's file lock. A child abandons inherited worker
objects and creates new state under its own PID. Failure to register libc fork
handlers disables the worker. The last guest `SYS_exit` drains and joins the
worker before exiting, preserving nonzero process exit status. This can add
bounded pending-write work at process shutdown. A hosted process that later
executes guest code can restart the worker. Ordinary translation does not join
or drain it. Forced process termination can lose pending cache work safely.

This is not background compilation, whole-program AOT, a cross-app shared cache,
or persistence for self-modifying/unpacked code. It cannot remove execution,
resource-loading or GPU bottlenecks. Actual game coverage and frame-time gains
still need measurement after deployment. Only the 4 KiB host kernel has device
validation; the page-size key prevents sharing with other configurations.

## Controls and reproducible validation

The product default is **off**. Read once per process:

| Environment | Android property | Meaning |
| --- | --- | --- |
| `BERBERIS_CODE_CACHE=1` | `berberis.code_cache=1` | Enable persistence and reuse |
| `BERBERIS_CODE_CACHE_DIR=/absolute/private/path` | `berberis.code_cache_dir` | Override the directory for isolated tests |

The normal app path needs no directory override. Changing a property requires
restarting the affected app. Disable with `berberis.code_cache=0`; existing disk
files may remain. Rebuilding the translator changes its identity, so previous
records are ignored and bounded eviction eventually replaces them.

From the Android tree, build with at most eight jobs:

```sh
source build/envsetup.sh
lunch lineage_waydroid_loongarch64-bp4a-userdebug
m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests \
    berberis_runtime_arm64_loongarch64_microbench
```

After reading `DEVICE.md`, run the integration helper against an already-running
Waydroid container:

```sh
python3 scripts/run-berberis-persistent-cache.py \
    --output ../logs/berberis-persistent-validation
```

It stages the test binary in a unique private directory, runs the full suite,
and separately enables the fresh-exec fixture. It verifies different guest and
host addresses and a child cache hit without a new compiler-produced record.
It does not deploy a library or change Android properties. Isolated actual
shared-library workloads use `LD_LIBRARY_PATH` and explicit process-local cache
settings; the loader's selected library is checked as well.

## Validation record

The local evidence directory is `logs/jit-persistent-cache-20260923/` in the
workspace. Keep builds, binaries and raw results there rather than in Git.

The suite covers relocation and execution, mixed-IR PC barriers, AES data
references, memory recovery, fresh counters and dispatch pointers, changed
source/settings/files, analysis-prefix dependencies, writable/decrypted pages,
mapping/publication invalidation, malformed/truncated/non-private files,
concurrent producers, libc/raw guest fork and worker stop/restart. Dedicated
exit tests include statuses 0, 7 and 127.

Initial separate-binary microbenchmarks showed large timing swings despite
identical code sizes. The retained `bench-final/` results were followed by
`paired-idle/`: both backends were compiled against the current headers into
one harness, with fixed guest/executable addresses and byte-for-byte output
comparison. All 49 controls pass; median execution differences range from
-0.59% to +0.75%. This is a cache-disabled regression control, not a cache
speedup measurement. Native host assembler tests pass 26/26.

The final full suite ran 440 tests: 439 passed and the opt-in cross-exec case
was skipped there, then passed separately. Its parent wrote a record at guest
PC `0x4100000100`; the child used `0x5300000100`, a different translator address,
and reported `hits=1 queued=0 written=0`. The isolated actual shared-library
runner also preserved guest `SYS_exit` statuses 0, 7 and 127 with caching both
off and on. The regression that previously turned status 7 into 0 is fixed,
and its failed exploratory evidence remains in `exit-status.log`.

The 64-instruction component test measured median compile preparation at
10.12 µs versus resident-cache preparation/load at 5.78 µs (101 samples,
about 43% less). This excludes disk preloading and executable installation and
is not a game-loading speedup. Final artifacts are in `candidate/`:

- Library SHA-256:
  `e7472ac1134d11fa6c4640bdbb8a3308c44558191f6234a0d1eae6e978a8468c`.
- Library ELF build ID: `99f7224003beaaee3dd2037213f020ea`.
- Tests SHA-256:
  `f71815a562ca4852bf575564e8b7091ce1dc7d344af557919856b2810dfc117d`.

Eight independent compiler-generated ARM64 families were each run in five
alternating rounds, pinned to one core, with 1,100 warmup calls and 2,000 measured
calls. Genshin and Angry Birds were force-stopped with the user's permission.
Old library, candidate cache-off, a fresh empty cache per process, and a populated
cache were compared. Every checksum passed, and separate bounded diagnostic
runs confirmed actual shared-library persistent hits in all eight families.
The selected `LD_LIBRARY_PATH` library was verified by the Android linker.

The table reports median percentage change against the **candidate with cache
off**; negative means faster. The measured loop in a cold process may overlap
background writes, so it is not a clean sustained-execution measurement.

| Workload | Empty cache warmup | Populated cache warmup | Empty cache measured loop | Populated cache measured loop |
| --- | ---: | ---: | ---: | ---: |
| decimal_parse | +2.73% | -2.65% | +0.85% | -0.07% |
| hash_bytes | -8.71% | -11.53% | -6.03% | -9.51% |
| rle_expand | +3.36% | -3.72% | +4.74% | -0.41% |
| pointer_chase | -15.69% | -14.04% | -10.36% | -12.51% |
| vector_mix | +2.60% | -0.56% | +2.42% | -0.05% |
| float_dot | +0.69% | +0.07% | +0.15% | -0.03% |
| indirect_calls | +2.00% | -1.87% | +3.90% | -0.11% |
| atomic_update | +1.53% | +0.18% | +4.56% | +1.41% |

Cache-off candidate measured-loop changes versus the installed baseline range
from -0.54% to +0.06%. Cold-cache RLE, indirect-call and atomic loops exceed a
3% slowdown in this short workload, so **this is not an all-configuration
performance-gate pass**. Background writing and reference-recording/code-layout
costs remain tradeoffs for a first run. Hash and pointer workloads also improve
with an empty cache; their warmed measured-loop gains cannot be attributed
solely to avoiding compilation. No opcode optimization was added in this slice.

Final first-call medians are 3.30–3.48 ms with caching off and 3.32–3.58 ms with
a populated cache; individual differences range from -0.03 to +0.22 ms. An
earlier idle run retained in `cache-workloads-idle/` had roughly +1 ms outliers
for pointer and floating-point first calls. First-call improvement is therefore
not established. Workload CPU snapshots with a populated cache change between
-1.12% and +1.55%, and median peak RSS increases by at most 372 KiB in this small
fixture. These snapshots are taken before the final exit drain and do not
include all process-shutdown I/O/CPU. They do not predict a game's full-cache
memory or launch cost.

Final evidence: `build-validated.log`, `validation-final/`,
`build-host-tests.log`, `assembler-tests.log`, `paired-idle/`,
`cache-workloads-final/`, `exit-status-final.log`, and `device-final.txt`.
The Native Bridge library, device test/microbenchmark targets and host test
target build successfully. After Blueprint formatting, `m nothing` also passes
the complete product configuration check (`product-config-final.log`).
The host boot ID remained `c7e53c59-2c30-4f27-82c3-8fa9d0d3668e`, Waydroid
remained running with `sys.boot_completed=1`, and the installed library hash
remained `51304fdb0b8a4de1ad729596d9b2ededc5d355b22473a3be932c4224adbffc8f`.
Those checks preceded deployment. The deployment record below supersedes the
installed-library and property state; game frame-time acceptance remains open.


## Deployment: 2026-09-23 14:45

Installed library SHA-256 is
`e7472ac1134d11fa6c4640bdbb8a3308c44558191f6234a0d1eae6e978a8468c`.
The old library and `waydroid.cfg`, `waydroid_base.prop`, `waydroid.prop` are
backed up at:

`/var/lib/waydroid/deploy-backups/20260923-144500-jit-persistent/`

`berberis.code_cache=1` is recorded in `[properties]` of the host Waydroid
configuration and in its base property file. The generated boot property and
Android runtime property both read `1` after restarting Waydroid. No global
cache directory override is set. IR and all previous optimization settings
are preserved. Images and Android application data were not replaced.

Post-deployment verification passes all 440 device cases (439 in the ordinary
suite plus the dedicated cross-exec case). Eight workload families pass checksums
using `/system/lib64/libberberis_arm64.so` without a library-path override, and
all eight confirm cache hits in later processes. Actual Android application
processes also create and populate private `code_cache/berberis-la64` directories
under their own UIDs, validating the default app path beyond root-run fixtures.
This is not a game performance measurement.

Waydroid entered `FROZEN` during the final two workload checks, causing a host
command timeout. Restoring the user's graphical window and unfreezing resumed
testing; the remaining checks passed. The failed attempt is retained in
`verification-progress.log`, with completion in `verification-resume.log`.
Android is booted, the graphical session/container are running, the host boot ID
is unchanged, and the post-deployment Android crash buffer is empty.

Evidence is under
`logs/jit-persistent-cache-20260923/deploy-20260923-144500/`:
`metadata.json`, `install.log`, `properties-after.json`, `validation/`,
`installed-workloads.json`, per-family diagnostic logs,
`default-app-cache-and-persistence.log`, and `verification-summary.json`.

For a switch-only rollback, set `berberis.code_cache=0` in both the persistent
Waydroid configuration and base property file, then restart Waydroid as the
normal desktop user. For a library rollback, stop the session/container and
restore the exact backed-up library and configuration files above, verifying
the library returns to SHA-256
`51304fdb0b8a4de1ad729596d9b2ededc5d355b22473a3be932c4224adbffc8f`.
Review subsequent configuration changes before replacing a whole config file.
Cache files can remain; disabling persistence or changing translator identity
makes them unused. Do not clear app data as part of rollback.
