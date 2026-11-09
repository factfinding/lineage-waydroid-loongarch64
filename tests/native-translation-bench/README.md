# Native LA64 versus translated ARM64 Android workloads

These drivers run selected open-source LLVM test-suite algorithms on the same
LoongArch64 Android device, once as native LA64 and once through the installed
Berberis ARM64 runner. They are **adapted workloads, not official SciMark scores,
the full LLVM suite, or a Geekbench score replacement**.

Upstream: https://github.com/llvm/llvm-test-suite

Pinned revision: `4c0824abd6755705b37248be0c83dc614154adbe`.
The checkout stays outside this integration repository, under
`../benchmark-workspace/llvm-test-suite`. Original sources and licenses remain
unchanged there. Only the local drivers and reproducible build/run scripts live
in this repository. In particular, LZMA uses Igor Pavlov's public-domain C
encoder/decoder in the bundled 7zip, without its old interactive console frontend.

## Workload matrix

| Family | Selected work and validation |
| --- | --- |
| SciMark2-C | FFT roundtrip (1024 complex values), 100x100 SOR, 64x64 LU, 1000-row/5000-entry sparse matrix, Monte Carlo; fixed input and checksum compared between architectures; FFT also checks inverse error |
| TSVC | ControlLoops, Reductions and IndirectAddressing, float and double; upstream algorithms, 256 repetitions, 17-digit checksum output; 256 preserves the selected `ntimes/LEN2` loops |
| Bullet | Upstream 3000-fall and ragdoll demo classes, 20 frames; compare object count and checksum of final positions/orientations; same random seed per invocation |
| 7zip LZMA | Level 5, 256 KiB dictionary, single thread, fixed 256 KiB mixed corpus, four encode/decode pairs; check codec return/status/consumed lengths, byte-exact roundtrip and compressed-data checksum |

Cross-architecture checksum tolerance is relative/absolute `1e-10`, or `1e-5`
for TSVC float/Bullet; LZMA checksums are exact. Nonfinite values, missing outputs,
wrong iteration order, process failures and timeouts invalidate the measurement.
These checks do not replace full numerical/corner-case translator tests.

## Build

From the integration repository:

```bash
python3 scripts/build-native-translation-bench.py --output ../benchmark-workspace/build-vector
python3 scripts/build-native-translation-bench.py --output ../benchmark-workspace/build-scalar --scalar
```

Both use the workspace's **same Clang 21 (`clang-r563880c`)**, generated Android
headers and matching Clang NDK libc++ static archives. Native linking uses local
Android platform bionic outputs; ARM64 linking uses NDK API 35 stubs and resolves
to the device's ARM64 bionic at runtime. The native API target is the port's
`10000`/current API. Runtime library identities are recorded separately; this
is not a claim that the two bionic implementations are identical.

Common flags: `-O3 -fno-fast-math -ffp-contract=off -fno-builtin`, no LTO.
LA64: `-march=loongarch64 -mabi=lp64d -mlsx -mno-lasx`.
ARM64: `-march=armv8-a -mno-outline-atomics`.
The scalar build additionally disables compiler loop and SLP vectorization;
it does not disable optimized assembly inside runtime libraries. The vector
build allows automatic NEON/LSX vectorization, retaining compiler remarks.
Native LASX is deliberately excluded from this initial 128-bit-vector comparison.
`build.json`, complete commands/logs, CMake toolchains and `compile_commands.json`
remain in the output directory. Build concurrency is limited to eight jobs.

## Device comparison

Read workspace `DEVICE.md` first. Keep the graphical Waydroid session visible
and competing applications idle. Run **one device benchmark at a time**:

```bash
python3 scripts/run-native-translation-bench.py \
    --build ../benchmark-workspace/build-vector \
    --output ../logs/native-translation-vector --rounds 3
python3 scripts/run-native-translation-bench.py \
    --build ../benchmark-workspace/build-scalar \
    --output ../logs/native-translation-scalar --rounds 3
```

Use `--cases fft lzma` for a narrow run; output directories must be new. Both
architectures run inside the same Android container, pinned to the same logical
CPU (default mask `1`), with execution order reversed on alternate rounds. The
script does not change frequency policy, so inspect variability/background load.
It stages binaries in a unique `/data/local/tmp/native-translation-bench-*`
directory and retains the archive, remote path, executable/runtime hashes,
commands, stderr/stdout, boot identity, properties and raw measurements.

Each process invokes the workload three times. The first is reported separately;
the next two supply the warm median, with six warm samples across three rounds.
Timing is `CLOCK_MONOTONIC` inside the program, excluding SSH, process creation,
ELF loading and static constructors. It includes each workload's setup, checks,
destruction and output; it is not isolated instruction latency. First invocation
is not end-to-end application cold-start time. LZMA additionally reports separate
codec encode/decode times. Persistent caching is disabled only in the benchmark
environment, so every process starts with fresh translations; ordinary in-memory
JIT compilation and warm execution remain enabled. Monitoring/profiling are off.
No device property, deployed library, app data, or existing cache is changed.

`summary.json` reports per-workload translated/native warm-time ratios, never an
aggregate score that hides a regression. Missing/failed pairs receive no ratio.
This ratio includes ISA/compiler/runtime differences and adaptation overhead;
it is a practical native baseline, not pure translator overhead or proof of an
attainable optimization speedup. The selected suite is single-threaded; it does
not measure multicore scaling, Android UI, hardware codecs, JNI, or GPU performance.
