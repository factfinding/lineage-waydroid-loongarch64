# General ARM64 translation workloads

These are deterministic, compiler-generated native-code kernels, independent of
any Android package name or game asset. `workloads.c` builds both as a native
reference program and as a freestanding ARM64 Linux/Android ELF. The ARM64 ELF
runs through `berberis_program_runner_arm64` and the explicitly selected Native
Bridge library. Algorithm implementations stay in guest code; they are not
replaced with host libc implementations.

| Case | Coverage |
| --- | --- |
| `decimal_parse` | Byte loads, decimal accumulation, conditional paths |
| `hash_bytes` | Dependent integer multiplication, XOR and loads |
| `rle_expand` | Variable-length expansion, stores and reduction |
| `pointer_chase` | Dependent indexed loads |
| `vector_mix` | Four-lane integer SIMD, shifts and bitwise operations |
| `float_dot` | Strict floating-point multiply/add and loads |
| `indirect_calls` | Volatile function-pointer dispatch, calls and returns |
| `atomic_update` | Atomic fetch-add and ordering, single-threaded |

Each case has fixed data and an independent Python result model in
`reference.py`. The runner checks the native reference, every translated result
and the workload's internal repeated-result checks. The floating-point fixture
uses exactly representable binary quarters and disables contraction. This is
not exhaustive FP coverage; retain the runtime differential tests.

Read the workspace `DEVICE.md` before accessing the device. Build the candidate
library/tests and run its correctness suite first. With Waydroid visible and
other applications idle, run from the integration repository:

```bash
scripts/run-berberis-workloads.py \
    --baseline /absolute/path/to/saved/libberberis_arm64.so \
    --candidate ../lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so \
    --output ../logs/workloads-comparison --rounds 5 --iterations 2000
```

The default compiler path is the workspace's ARM64 NDK 28.0.13004108 Clang;
`--clang` selects another toolchain. The host reference uses `cc`. The script
stages the two libraries in a unique `/data/local/tmp` directory and checks
Android linker's dependency listing to confirm each selected library. It does
not replace the installed Native Bridge, restart applications, or change device
properties. It sends `KEYCODE_WAKEUP` before each case to keep the visible
container awake. If the container is already frozen, show the Waydroid window
first. Staged artifacts and local raw results remain available for inspection.

Runs alternate baseline/candidate order and pin to the same CPU mask (default
`1`, CPU 0). Both libraries use IR on, cold threshold 4, upgrade threshold 1000,
and a 64-instruction region limit. Profiling/journaling are off. `first_ns`
measures one kernel call in a new process, including its cold translation; it
excludes process startup, preparation and library loading. After 1,100 warm-up
calls, `elapsed_ns` measures the requested batch, including result checks and
call overhead. It is not per-instruction time or application startup time.

`cpu_us` is cumulative process user+system CPU through the measurement, including
initialization and warm-up; it does not isolate JIT compilation. `maxrss_kb`
is peak process RSS, including shared libraries, not generated-code pool size.
Use the microbenchmark's compile-stage timers and generated sizes for those
specific compiler costs. Raw per-run values, medians, min/max timings, hashes,
linker listings and host boot identity are saved. A median sustained slowdown
above 3% makes the runner exit nonzero; inspect variability and repeat a
controlled comparison before attributing a noisy result to code generation.

These eight workloads are the first general workload matrix, not full Android
applications. They do not replace JNI/callback/signal/multi-thread correctness
checks or end-to-end startup, media and game regressions. No aggregate average
may hide a confirmed regression in a workload family.
