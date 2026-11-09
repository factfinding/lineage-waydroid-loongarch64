# Geekbench capture: interpreter-heavy execution

Date: 2026-09-21. The user ran Geekbench and requested sampling to stop after
one completed **File Compression / 文件压缩** test. This is a diagnostic capture,
not a completed benchmark score or a controlled performance comparison. Exact
subtest start/end markers were not recorded.

## Capture and identity

- Window: 20:31:28.403–20:38:06.595 UTC+08:00, **398.192 seconds**.
- System-wide `perf record -a -e cycles:u -F 99 -T --sample-cpu`, all eight
  online logical CPUs. No affinity or runtime property changes, restart or
  application-data changes. Recording stopped at the user's request.
- **49,202 samples**, zero reported lost samples; **34,456** belong to the app.
- Actual package: `com.primatelabs.parkdale`, activity
  `com.primatelabs.geekbench.HomeActivity`, version `7.1.0` / `703456`,
  primary ABI `arm64-v8a`. Host PID **9910**, Android PID **7040**.
- App samples run from perf timestamp 4227.663564 to 4578.197222 (350.534 s).
  The recording includes time before the workload started.
- Library SHA-256:
  `83f57f2e657651280132c10a0a3f69e13ea16e3fbb0b7d65f26d6baf69d0fe99`.
  Integer IR remains enabled.
- Host: Loongson 3A6000, kernel `7.1.13-aosc-main-4k`, 4096-byte pages;
  boot ID `2b7c9f8e-0a4c-46bc-8cee-0e31964d43a6` remained unchanged.

## Results

Percentages below are **period-weighted sampled user-space CPU cycles within
PID 9910**, not percentages of wall time, instruction counts or inclusive
call-chain costs.

| Sampled code category | Share |
| --- | ---: |
| Interpreter decoder functions | 42.97% |
| Interpreter execution, batching and entry functions | 25.30% |
| Generated executable mappings, including possible trampolines | 16.53% |
| Native libc | 7.42% |
| Other Berberis functions / unresolved library addresses | 7.39% |
| Other libraries | 0.38% |
| Explicitly identified compiler functions | 0.017% |

The interpreter categories together account for **68.27%**. Leading individual
functions include `DecodeSimdFp` (25.64%), `DecodeInstruction` (15.16%), and
`InterpretBatch` (8.90%). Samples also hit `Interpreter::CryptoAes` (2.25%),
`CryptoSha3Reg` (1.62%), `CryptoSha2Reg` (0.52%) and several generic SIMD and
single-source integer handlers. These establish executed interpreter families;
they do not identify every exact guest encoding or assign each instruction to
a named benchmark subphase. AES/SHA helpers are present in the interpreter,
while the sampled LA64 Lite translator had no corresponding crypto lowering.

**99.83%** of app user-cycle weight belongs to `pool-6-thread-1`, host TID
**10199** / Android TID **7226**. This thread migrated across CPUs. Its post-stop
snapshot allows CPUs `0-7`; this is not evidence of a translator-wide single-core
restriction. The snapshot's lifetime scheduler totals are 366.211 CPU seconds
and 0.144 seconds of run-queue waiting; these are contextual lifetime totals,
not an exact delta over the capture window. The observed interval does not
exercise meaningful multi-worker benchmark scaling.

The evidence prioritizes reducing interpreter fallback and repeated decoding.
First identify independent ARM64 encodings for the sampled SIMD, crypto and
bit-operation paths; add generic JIT lowerings or specialized helpers with
independent semantic/encoding checks. Preserve fault, signal and write-through
contracts and verify multiple workloads. More background compiler workers are
not the first optimization suggested by this capture. The tiny compiler-symbol
share excludes shared allocators/helpers and is not a complete compiler timer.

## Symbol validation and limitations

The recorded `PERF_RECORD_MMAP2` range, file offset and build ID match the
post-stop process map and local unstripped ELF. Build ID is
`cebabe079db1c2c53db7772dd5f15abd`; executable segment bytes match the deployed
stripped library. Berberis functions are resolved using containing symbol extents.

The name-based telemetry detector looked for `geekbench` and missed the actual
`parkdale` package. Thus there is **no per-second app `/proc` telemetry** for
this run. System-wide perf still captured its process/thread samples and mapping
records; those are the basis of the results above. Future capture discovery
must include the verified package or UID rather than a display-name substring.

`/data/local/tmp/perf-7040.map` contains old `workloads-arm64` records from a
reused namespace PID. It was preserved but **rejected as stale**. Generated-code
samples are not assigned guest functions from that file. No call stacks or
sampled guest register state were recorded. Kernel time and off-CPU waits are
outside `cycles:u` attribution. The telemetry monitor itself accounts for about
4.20% of system-wide sampled user cycles; there is no unprofiled score baseline.

`perf report --header-only` warns `Invalid HEADER_EVENT_DESC: nre=2 sz=144`;
normal record/report/script decoding yields all 49,202 recorded samples with
no unparsed nonempty sample lines and zero reported lost samples. The warning
is retained; this capture is not used to assert a precise benchmark score.

Evidence: `logs/geekbench-20260921-203100/`, including raw device data,
`analysis.json`, `analyze.py`, recorded MMAP events, matching ELF checks,
post-stop thread snapshot, capture metadata and logcat. Remote evidence remains
at `/home/noctis/geekbench-20260921-203100/` on `la64-device`.

The subsequent [SIMD/crypto JIT candidate](BERBERIS_CRYPTO_SIMD_20260921.md)
implements and independently checks a first subset of these families. It is
now deployed, but has not yet been measured in a repeat of this Geekbench workload.
