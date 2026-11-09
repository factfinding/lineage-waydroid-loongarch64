# Pure integer SIMD IR validation

The hot LA64 tier now admits MOVI/MVNI, AND/ORR/EOR/BIC/ORN/NOT and non-saturating
ADD/SUB vector nodes into the existing integer IR spans. Q=0 clears the upper
half. Constants and simple identities fold without removing any architectural
write. Unsupported operations and internal entries terminate fact propagation.

Read `../../../DEVICE.md` before running device commands. The helpers stage
private executables/libraries; they do not replace the installed bridge.

Independent assembler/decoder check, from the workspace root:

```sh
python3 lineage-waydroid-loongarch64/tests/simd-ir/check-encodings.py \
    --output logs/simd-ir-encodings
```

This assembles 498 legal operand/width/immediate fixtures with LLVM's AArch64
assembler, then checks their decoded roles and immediate values with a host C++
probe. Device `SimdIRTest.*` cases additionally compare all architectural state
against the interpreter, use an independent byte-carry arithmetic model, and
cover aliases, every prefix, cache coherence, unsupported vector writers,
conditional execution, branch entries, signals and actual memory faults.
The cases live beside the existing integer/memory IR tests; there is no separate
build module or `TEST_MAPPING` change.

Build after Android envsetup/lunch:

```sh
m -j8 libberberis_arm64 berberis_runtime_arm64_loongarch64_tests \
    berberis_runtime_arm64_loongarch64_microbench
```

Run the standard `scripts/run-berberis-microbench.sh` workflow for full device
correctness and 23 existing performance controls. Additional microbench names:
`ir_simd_constants`, `ir_simd_identities`, `ir_simd_mixed`, `ir_simd_live`.
Use `--integer-ir`; compare with `--no-simd-ir` on the same executable. These are
synthetic regions, not application performance predictions. The independent
parameter controls only test compilation; production still uses the existing
integer IR runtime switch and only enables it for hot upgrades.

Compare two libraries using the same previously built open-source ARM64 ELF:

```sh
python3 lineage-waydroid-loongarch64/tests/simd-ir/run-workloads.py \
    --build benchmark-workspace/build-vector \
    --baseline /path/to/old/libberberis_arm64.so \
    --candidate /path/to/new/libberberis_arm64.so \
    --rounds 5 --output logs/simd-ir-open-source-ab
```

Build inputs come from `scripts/build-native-translation-bench.py`. The runner
verifies build/staged hashes and each bridge's linker selection, obtains a
native LA64 checksum reference, and alternates baseline/candidate order. Each
fresh process runs its workload three times; report the first invocation
separately and use the two subsequent invocations for steady medians. CPU 0,
cache/profiling environment and input ELF are identical. Global properties,
installed bridge hash and host boot identity must remain unchanged. This tests
single-thread kernels; it does not measure game frame rates or multicore scores.
