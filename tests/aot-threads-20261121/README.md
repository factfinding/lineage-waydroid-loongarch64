# Version 2 AOT compiles on several threads (2026-11-21)

Berberis change: `berberis.aot_compile_threads` (1-8, default 4, read by each
system worker). A version 2 build plans every function window first, then
compiles them in batches of 64 on that many threads and appends the units in
window order. Each window of a batch starts from the shared FP helper plan of
the earlier batches; their additions join the plan in window order, so the
artifact depends on the batch size and not on the thread count. Private
compiles stay single-threaded. Not deployed; the deployed library is still
`409f6691`.

Test binary `329fb4dd7f69` (sha256 prefix), built from the candidate tree.
The device was idle (Genshin closed, no system AOT job running) for the timing
runs.

## Correctness

- `full-suite-summary.txt`: the whole `berberis_runtime_arm64_loongarch64_tests`
  in the container, 4459 passed, 24 opt-in benchmarks skipped, none failed.
- `MappedAotTest.CompileThreadsDoNotChangeTheArtifact`: the guest `libm.so`
  built with 1 and 4 threads gives identical artifacts (more than 128 units,
  so several batches).
- `bench.txt`: Genshin's `libgmesdk.so` built with 4, 2 and 1 threads gives
  byte-identical artifacts.

## Compile time (`bench.txt`, `aot-threads-bench.sh`)

`libgmesdk.so`, 20586 units, complete compile like a system worker
(SystemCompileParams, no entry):

| threads | wall s | process CPU s |
|---:|---:|---:|
| 1 | 17.4 | 17.3 |
| 2 | 10.0 | 17.9 |
| 4 | 7.8 | 21.7 |

Speedup 2.2x with four threads. Window planning, unit emission, binding
patches and hashing stay on one thread (about a fifth of the one-thread time
by Amdahl's law), and four threads cost 25% more CPU than one.

## Artifact size (`compare.txt`, `aot_compare.py`)

New 4-thread artifacts against the system store's artifacts of the same
sources, built sequentially by library `409f6691` (same code generation):

| library | units | units that grew | code bytes | file bytes |
|---|---:|---:|---:|---:|
| libgmesdk.so | 20586 | 16 | +45912 (+0.07%) | +0.05% |
| libMmoron.so | 11185 | 21 | +56752 (+0.13%) | +0.09% |
| libcrypto.1.1.so | 14085 | 0 | 0 | identical |

Units that grew keep a local copy of an FP helper that a unit of the same
batch used first; none shrank, appeared or disappeared, and entries are equal.
A unit's code hash covers its patched PC-relative binding displacements, so
every unit after a grown one in the same chunk has another hash at the same
size.
