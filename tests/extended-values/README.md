# Allocation across memory, FP and bounded control flow

Read the workspace `DEVICE.md` before device operations. This extends the hot
value IR without application identifiers or benchmark-specific dispatch.

Each GPR/SP or full-width vector definition has its own value identity. Ordinary
integer loads/stores retain their original order and recovery points. Before a
possibly faulting access, reaching definitions are published through the existing
architectural caches; its recovery snapshot therefore restores the exact state
before the access. Successful execution continues to use allocated temporaries.

The audited `DecodeFpSpan` operations retain their existing FPCR/FPSR, NaN,
denormal and local slow-path behavior. FP nodes remain effectful even when their
result is overwritten. `DecodeValueFp` also admits scalar S/D ABS and NEG,
including complete zeroing of inactive lanes. Allocation uses t3–t8/a0–a2 and
vr17–vr23. Values crossing FP prefer surviving GPRs; additional live GPRs can
save/restore through otherwise unused vr17–vr23 slots around the audited FP leaf.
The vector inputs, outputs and live intervals exclude occupied save slots. A
plan without sufficient spare registers retries the conservative allocation.
Flag calculations retain their separate clobber mask.
The fixed caches, r21, tp, s7, s8 and callee-saved FP registers are not allocated.
Slow continuations capture their own operand bindings. This does not extend the
set of FP instructions with fully validated semantics or enable fast-math.

Conditional forward edges may merge within a group. Unchanged incoming values
keep their identity; known differing versions use parallel register edge moves.
An edge use survives the predecessor's final definition and its FP/flags scratch
clobbers, preventing premature coalescing and unpreserved edge operands. Unknown incoming versions still materialize from reconciled cache/home
state. Architectural checkpoints remain in place on all paths. A simple
backedge to the group entry also uses parallel register moves,
including cycle breaking, and retains cooperative pending-signal exit checks.
Loop recovery masks include all cache slots written by the loop, initialized
before its first iteration. A fault early in a later iteration therefore also
exports versions carried from the previous iteration.
Conditional forward joins may also occur inside a loop with a single final
backedge to its entry. Outside entries into the middle, forward unconditional
jumps, helper calls, unaudited operations and self-profiling loops retain the
existing JIT lowering. There is no spill stack or arbitrary global CFG allocator.
Allocated groups containing same-width FP operations separated by audited
integer, memory or integer SIMD nodes can share the FP environment. Guard bits
refer to allocated vector slots while this path is active; redefinitions and
new inputs invalidate their slots. Slow continuations capture value bindings.
Branches close the environment before taking an edge; fallthrough closes before
a join label. Constant scratch facts expire at FP operations and control joins.
Rejected plans preserve the original lowering of tiny islands.

Pure integer expressions use versioned operands for local common-expression
elimination. Stores retain expression facts; loads invalidate their destination;
other effects reset them. Pure loop invariants can compute into pinned temporary
registers before the loop, but publish architectural results at their original
guest instruction. If hoisting cannot allocate, the ordinary plan is retried.
Pressure failures can retain a bounded prefix and continue from its architectural
publication point. FP/memory effects are never removed or reordered.

Node metadata is reused by allocation and emission. Prefix counts replace
per-value crossing scans, and input lists avoid rescanning all values at each
instruction. The five per-process switches `enable_value_cse`,
`enable_value_splitting`, `enable_loop_joins`, `enable_fp_bridges` and
`enable_fast_value_analysis` are included in persistent configuration identity.
The CSE switch also controls pure loop invariant hoisting.

Integer value IR includes low-width MUL/MADD/MSUB and general SBFM/BFM/UBFM.
Pure SIMD allocation includes multiply, immediate shifts, equality/unsigned
comparison, ZIP/UZP/TRN and EXT, as well as the previous logical/add/sub nodes.
Modified-immediate encodings with immh=0 remain distinct from immediate shifts.
Q=0 operations normalize the register value before publishing it.

The additional defaults `enable_expanded_value_ops`, `enable_unified_fp_values`,
`enable_fp_value_preservation`, `enable_value_edge_moves` and
`enable_compact_dispatch` also participate in persistent configuration identity.
`--no-expanded-optimizations` controls this group for microbench attribution.
Compact indirect dispatch uses BSTRPICK/ALSL to shorten the existing two-level
lookup. Both live table loads remain, preserving PAC/TBI masking and invalidation
semantics without a mutable target cache or changes to the entry ABI.

The independent switch is `LiteTranslateParams::enable_extended_value_ir`,
included in the persistent cache key, or microbench `--no-extended-value-ir`.
It has no effect unless integer/value IR, mapping, deferred writeback and memory
recovery are enabled. Forward joins additionally require forward linking.

Build the library, runtime tests and microbench with at most `-j8`. Narrow tests:

```text
ExtendedValueIRTest.*:GeneralValueIRTest.*:ValueOptimizerTest.*:ValueIRTest.*:FpSpanTest.*:DeferredWritebackTest.*:PersistentCodeCacheTest.*SurviveDiskRelocation:PersistentCodeCacheTest.*SurvivesDiskRelocation
```

Coverage includes memory widths/sign/addressing/aliases, independent ARM FP
prefix oracles, both forward paths and conditions, phi reconciliation, loop
counts and swaps, mixed FP/memory loops, first/later-iteration PROT_NONE faults, host signals,
pending-signal exits and disk relocation of allocated FP slow continuations.
Vector-only joined sequences exercise the independent FP-span-off configuration.
The host signal fixtures are not a complete guest signal ABI validation.

For alternating same-executable attribution:

```bash
python3 tests/value-ir/run-ab.py \
    --baseline /path/to/microbench --candidate /path/to/microbench \
    --disable-extended-values-baseline --rounds 5 --iterations 1000000 \
    --benchmarks ir_cross_memory ir_cross_fp ir_cross_branch ir_cross_loop \
        ir_value_chain ir_value_dead ir_writeback_gpr ir_writeback_memory \
        ir_simd_mixed ir_fp_live mixed fp_span_fma_s \
    --max-regression-percent 3 --output /path/to/new-results
```

These constructed cases report latency, generated size, compilation cost and
allocation/crossing counters; they do not establish application speedup. Also
run the full runtime suite, separate cross-exec reuse, eight ARM workloads and
the open-source native-LA64/reference comparison described in `../value-ir/`.
All comparison switches are per-process and preserve installed app settings.

For the subsequent general optimizations, use the same binary on both sides
with `--disable-general-baseline`. Include `ir_general_cse`,
`ir_general_pressure`, `ir_general_join_loop`, `ir_general_fp_memory` and the
existing cross-memory/FP/control cases and unchanged controls above. The new
flag disables all five switches in the baseline process. Reused node metadata
and emission input lists are common implementation improvements in both runs;
compare with the frozen previous binary to measure their compilation impact.

For the expanded family and allocation comparison, use the same executable on
both sides with `tests/value-ir/run-ab.py --disable-expanded-baseline`.
New scenarios are `ir_expanded_mul_bitfield`, `ir_expanded_simd`,
`ir_expanded_fp_pressure` and `indirect_regions`; existing branch, memory and FP
scenarios remain useful controls. Compare against the previous executable and
real compiler-generated ARM workloads as well. See the dated runtime report for
measured results and validation limits.
