# Integer value IR validation

For the subsequent memory/FP/control-flow extension and its separate switch,
see [extended value validation](../extended-values/README.md). The description
below documents the original pure-integer allocator. The subsequent general
optimizations add bounded pressure splitting, expression elimination, loop
invariants, joined loops, FP bridges and shared analysis metadata; the linked
validation guide describes their current switches and comparison procedure.

Read `../../../../DEVICE.md` before device operations. This feature has no
application identifiers or workload-specific dispatch. It operates on pure,
single-entry integer spans admitted by the existing hot IR tier.

The value graph gives each definition a separate identity, treats SP and ZR
separately, marks final architectural definitions as live, and propagates
liveness backwards. Linear scan assigns nine caller-saved temporaries and can
reuse a dying input's register. Pressure overflow keeps the original lowering
for the complete span. There is no new spill stack, helper ABI or fault point.
Final results refresh the existing architectural caches; their existing
writeback/signal/recovery contract remains in force. This phase does not carry
values across memory, FP, control-flow or helper boundaries.

Admission uses instruction dataflow and the existing architectural cache map.
A cheap prepass rejects spans without dead definitions, repeated uncached
publications or enough forwarded uncached reads to pay for live-in copies.
The initial IR filter also admits long all-live chains that exceed the seven
fixed cache slots. No graph is allocated for the common cached ADD-immediate
control case. Total compilation time includes these checks;
`value_analysis_ns` measures only graph construction and allocation.

Build `libberberis_arm64`, `berberis_runtime_arm64_loongarch64_tests` and
`berberis_runtime_arm64_loongarch64_microbench` with at most `-j8`.
The narrow correctness filter is
`ValueIRTest.*:PersistentCodeCacheTest.ValueIrDefinitionsSurviveDiskRelocation`.
It includes randomized interpreter/legacy comparisons, aliases, width changes,
SP/ZR, pressure rejection, entry boundaries, real PROT_NONE recovery and an
asynchronous signal followed by cooperative backedge exit. The custom signal
fixture is not a complete guest signal ABI test.

For same-executable attribution:

```bash
python3 tests/value-ir/run-ab.py \
    --baseline /path/to/microbench --candidate /path/to/microbench \
    --disable-values-baseline --rounds 5 --iterations 1000000 \
    --benchmarks ir_value_dead ir_value_chain ir_value_alias ir_value_live \
        ir_register_live ir_writeback_gpr ir_writeback_memory ir_fp_live mixed \
    --max-regression-percent 3 --output /path/to/new-results
```

The controls are per-process. The scripts do not change installed libraries or
global properties. Validate the complete device suite and independent cross-exec
reuse, then run `scripts/run-berberis-workloads.py` and
`tests/simd-ir/run-workloads.py` against the frozen installed baseline. Preserve
failed runs and compare checksums as well as runtime and generated size. Neither
the constructed sequences nor code size alone establish application speedup.
