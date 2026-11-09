# Bounded persistent cache v2 and historical prewarming

Date: 2026-09-23. Status: library deployed and persistence enabled on the local
device. The deployment supersedes the v1 library identified in
[the original cache report](BERBERIS_PERSISTENT_CODE_CACHE_20260923.md).
Full images were not rebuilt; the product default remains off.

## Behavior

The 16 MiB v1 disk limit was almost full for `com.tencent.jkchess`. Raising it
alone would also raise startup memory usage because v1 decoded every disk
record. V2 separates disk storage from decoded resident records:

- Default disk quota: **128 MiB per app**, configurable from 1 to 1024 MiB.
- Default resident record allocation budget: **16 MiB per process**, configurable
  from 1 to 64 MiB. Recency-based eviction drops decoded cache records, not
  already-installed executable code. This is not a total application/JIT RSS cap.
- Each record is independently compressed with native zlib at level 1 on the
  low-priority worker. Incompressible records retain their raw encoding. The
  Native Bridge already statically links libz; no new shared-library ABI is added.
- Each shard starts with a small checksummed catalog. A demand read seeks to one
  record and decompresses only that record. Startup retains a fixed 256 KiB
  Bloom filter instead of an unbounded in-memory catalog. Definite misses avoid
  disk requests; uncertain misses enqueue bounded worker requests.
- Successful loads and newly persisted hot regions update a bounded history of
  16,384 keys. Startup selects recent historical records within its memory
  budget. A missing/corrupt history permits at most four recent seed records per
  shard. Disabling prewarming preserves asynchronous demand reads.
- A first request whose record is not resident falls back to the ordinary JIT;
  the compiler never waits for disk reading/decompression. A later attempt can
  use the worker-loaded record. History prewarming makes relevant records
  available earlier on subsequent runs. It does not compile unseen functions
  or publish executable code in the background.

All normal source identity checks, translation-option/build-ID keys,
relocation validation, recovery metadata installation and invalidation epochs
remain in force. A hit still passes through the existing executable-memory and
translation-cache publication paths. The first use of a source mapping can
still perform synchronous backing-file validation. The new disk format does
not remove this cost or the ordinary cold interpretation threshold.

When identical instruction bytes acquire a new backing-file identity, a newly
compiled record replaces the stale resident record as well as its disk entry.
Demand loads hold shared ownership while another thread evicts/replaces their
resident index entry. Startup prewarming does not evict more recently requested
records to install an older historical entry.

## Bounds, format and process lifetime

Storage remains sharded into 64 files, `v2-00.bin` through `v2-3f.bin`. The disk
quota reserves 524,368 bytes for the maximum history file; the remainder is split
equally between shards, including their catalogs and headers. A shard also has
an 8,192-entry safety bound. Disk eviction remains insertion order within a
shard. A reduced disk quota is applied during the next process's startup scan.

A single locked `pending` file provides atomic replacement. It can temporarily
add at most the larger of one shard's quota or the history reservation beyond
the configured disk limit. Old shard payloads are streamed in at most 64 KiB
chunks rather than allocating a whole enlarged shard. Multi-process writes
merge with the current file under a nonblocking cache-wide file lock. History
merges observed keys with the latest on-disk history, normally every 30 seconds
and during an explicit drain or normal last-guest-thread exit.

The resident budget accounts for decoded vector capacities, strings, shared
ownership and conservative index-node overhead. Additional memory includes
bounded history/index scratch, the 256 KiB Bloom filter, a 128-job / 2 MiB write
queue plus one in-flight batch, up to 128 pending demand-read keys, one bounded
shard catalog and per-record compression buffers. Concurrent loads can hold
references to evicted records until relocation finishes. Executable code pools
continue to have their existing lifetime. Increasing the disk quota does not
cause all disk contents to become resident; these auxiliary bounds remain
independent of the configured total disk capacity.

Catalog counts/offsets, namespace, raw/packed sizes, exact decompressor input
and output lengths, inner checksums and relocation metadata are all checked.
One damaged compressed record does not invalidate a valid neighbor. Checksums
are corruption detection, not authentication against an attacker with access
to the same application's private files/process.

Both libc fork and raw guest clone still quiesce cache file descriptors. Fork
children abandon copied thread/mutex state. Worker stop, restart and final
`SYS_exit` draining preserve the existing exit-status behavior.

V2 uses a new format and translator build identity. At next startup it removes
only private regular v1 shard files owned by that app; it does not clear app
data or shader caches. The new translator must accumulate fresh code records.
Old-format and new-format benchmark directories are deliberately separate.

## Controls

Read once when a process creates its cache:

| Environment | Android property | Default / accepted values |
| --- | --- | --- |
| `BERBERIS_CODE_CACHE` | `berberis.code_cache` | Existing opt-in; `1` enables |
| `BERBERIS_CODE_CACHE_DIR` | `berberis.code_cache_dir` | App-private `code_cache/berberis-la64` |
| `BERBERIS_CODE_CACHE_DISK_MB` | `berberis.code_cache_disk_mb` | 128; integer 1–1024 MiB |
| `BERBERIS_CODE_CACHE_MEMORY_MB` | `berberis.code_cache_memory_mb` | 16; integer 1–64 MiB |
| `BERBERIS_CODE_CACHE_PREWARM` | `berberis.code_cache_prewarm` | Enabled; `0` disables historical preloads |

Malformed or out-of-range numeric settings use the default. Changing a property
requires restarting the affected app. Cache size/prewarm options do not change
code-generation keys. The product-wide cache switch remains off by default;
the local deployment enables it and explicitly persists the 128 MiB disk,
16 MiB resident and enabled-prewarming settings across Waydroid restarts.

## Validation and measurements

Evidence directory: `logs/jit-persistent-v2-20260923/` in the workspace.

The source implementation adds coverage for compressed/raw execution,
asynchronous demand reads, definite misses, independent resident eviction,
historical priority, quota eviction/reduction, malformed catalogs and compressed
payloads, stale resident replacement, cross-process merging, corrupt-history
fallback, legacy cleanup and stopping/restarting after demand reads. Existing
ASLR/relocation, instruction equivalence, invalidation, memory recovery and
libc/raw-fork tests remain part of the complete suite.

A read-only snapshot of the actual game's old cache contained 14,991 records
and 16,742,478 bytes. An offline level-1 zlib estimate produces 11,277,444 bytes
of v2 shards including their catalogs, or 11,757,236 bytes including history
for all those records: **29.78% smaller**. This is a size estimate over v1 data,
not a game speedup or proof of native-Android compression throughput. The host
zlib implementation used for the estimate can differ slightly from Android's.
The game's cache was not rewritten by this measurement.

Use the existing full correctness/cross-exec helper first, then:

```sh
python3 scripts/run-berberis-cache-workloads.py \
    --baseline /path/to/installed-v1-libberberis_arm64.so \
    --candidate /path/to/candidate-libberberis_arm64.so \
    --output ../logs/cache-v2-workloads --rounds 5
```

The helper checks independent native/reference results, verifies which library
the loader selected, populates separate caches, proves hits in later processes,
and alternates cache-off, cold-cache and warm-cache controls across eight ARM64
workload families. The fixture now reports its 1,100-call warmup interval as
`warmup_ns`, separately from first-call and steady-loop time. Its CPU/RSS values
are sampled before the final exit drain and exclude some shutdown work. The
small kernels do not establish full-cache game startup or frame-time gains.

## Final candidate results

Candidate Native Bridge SHA-256:

`df9ca1bdc8f15e38267b74c3a8e28cdc6eac2adba991ddc1df46157499802ab0`

Build ID: `0bd2ae8f6963ca8711c6a611b56cb217`. The library, device tests and
microbenchmark build successfully; `m nothing` validates product configuration.
The ELF shared-library dependency list is identical to the installed v1 library.
Full images were not rebuilt.

All **457 distinct device cases pass**: 456 ordinary cases plus the dedicated
fresh-exec case. The child uses different guest and host addresses, records a
cache hit and queues no new compiler-produced record. The enlarged-shard fixture
persists 67 records / 328,381 bytes in one shard, exceeding the old 256 KiB shard
limit, while decoded resident records occupy 59,967 bytes under a 65,536-byte
budget. An evicted record is subsequently loaded and its relocated machine code
compared byte-for-byte with fresh compilation.

Five alternating rounds cover eight workload families and six configurations
(v1/v2, cache off/cold/warm), with 240 checked timed executions. Separate
population/diagnostic runs prove cross-process hits for every family in both
libraries. Steady-loop median changes relative to the same v1 mode:

| Workload | Cache off | Warm cache | Cold cache |
| --- | ---: | ---: | ---: |
| decimal_parse | +1.48% | -0.45% | -0.09% |
| hash_bytes | -0.16% | +0.45% | +2.77% |
| rle_expand | +0.80% | +1.68% | +2.11% |
| pointer_chase | -0.34% | -0.75% | +1.42% |
| vector_mix | -0.20% | -0.19% | +1.13% |
| float_dot | -0.04% | +0.17% | -0.03% |
| indirect_calls | +0.47% | +0.06% | +0.82% |
| atomic_update | -0.19% | -0.33% | +2.35% |

All these steady-loop comparisons stay below the 3% regression threshold. This
does not establish a faster first call: v1/v2 warm first-call medians differ by
approximately -0.024 to +0.041 ms. Small-fixture warm peak RSS rises by 300–684 KiB,
including fixed index/history support; this fixture does not exercise a full
16 MiB resident budget. Cold v2 is still 3.77–6.60% slower than cache-off v2 in
vector, RLE, indirect-call and atomic steady loops. First-run reference recording
and background persistence retain costs, even though comparisons with cold v1
remain within 3%. These costs and earlier measurements must not be presented
as an all-mode speedup.

The first expanded corruption-neighbor test encountered an allowed transient
miss while a queued read held the worker I/O guard. The test now drains that
read before requiring a hit for the unaffected neighbor. The nonblocking
production fallback was preserved; the failed attempt remains in
`validation-final/`. The passing final run is `validation-complete/`.

Other evidence: `build-4.log`, `build-tests-final.log`, `product-config.log`,
`artifacts.json`, `workloads-final/`, `jkchess-compression-estimate.json` and
`device-final.log`. The earlier `microbench/` run includes full correctness, all
microbenchmark scenarios and hardware perf counters before the final resident
replacement edge-case fix; final shared-library timing uses the candidate above.

At completion of isolated validation, the host boot ID remained
`c7e53c59-2c30-4f27-82c3-8fa9d0d3668e`; Android was booted, the crash buffer was
empty and the installed library was still v1
(`e7472ac1134d11fa6c4640bdbb8a3308c44558191f6234a0d1eae6e978a8468c`).
No deployment, restart, property change or game-cache rewrite occurred during
that validation. The
background 金铲铲 process was stopped for isolated performance testing under
the existing test authorization.

## Local deployment, 17:52–17:56 CST

The user authorized deployment. The existing overlay library and all three
Waydroid configuration/property files were backed up to:

`/var/lib/waydroid/deploy-backups/20260923-175219-jit-persistent-v2/`

The Native Bridge overlay now has the candidate SHA-256 above. Waydroid was
restarted as desktop user `noctis`; Android reports `sys.boot_completed=1`.
The host boot ID is unchanged. Both the overlay and container-visible library
hashes match, and the actual program runner resolves
`/system/lib64/libberberis_arm64.so` without a library-path override.

The following settings are persisted in `waydroid.cfg` and
`waydroid_base.prop`, regenerated in `waydroid.prop` and verified inside Android:

```properties
berberis.code_cache=1
berberis.code_cache_disk_mb=128
berberis.code_cache_memory_mb=16
berberis.code_cache_prewarm=1
```

IR remains enabled and no global cache-directory override is set. Post-deployment
validation passes all 457 distinct device cases, including fresh-exec relocation
with different guest/host addresses and no newly queued code in the child.
Separately, all eight ARM64 workload families pass both population and subsequent
process checks using the installed library and persisted cache properties:
16 checked executions, with a persistent hit for every family.

Normal Android UIDs are generating private `v2-xx.bin` and `v2-history.bin`
files with mode-0700 cache directories. 金铲铲 was not launched for this check;
its v1 shards remain until its next cache initialization, when the worker will
remove eligible legacy shards and accumulate new records. Application data and
GPU shader caches were not cleared. Game frame-time improvement is unmeasured.

The crash buffer is **not empty**: Instagram boot-receiver processes 3526 and
4357 logged `setjmp checksum mismatch` at 17:55:11 and 17:55:37. The first process
then died. The same signature and boot-receiver context were recorded before
persistent caching, in the September 21 Antutu deployment report; this does not
establish the cause of the current occurrence or exclude a v2 contribution.
No global cross-application crash-free claim is made.

Evidence: `logs/jit-persistent-v2-20260923/deploy-20260923-175219/`, especially
`metadata.json`, `backup.log`, `install.log`, `validation/`,
`installed-workloads.json`, the eight diagnostic logs, `app-private-cache-files.json`,
`post-deploy-summary.json`, `post-deploy-crash.log` and `post-deploy-events.log`.

Rollback uses the exact backup above: stop the user session/container, restore
its library, `waydroid.cfg` and `waydroid_base.prop`, then start the container and
the `noctis` graphical session. The v1 library hash must be
`e7472ac1134d11fa6c4640bdbb8a3308c44558191f6234a0d1eae6e978a8468c`.
Retain the backup and verify generated properties and Android boot after rollback.
