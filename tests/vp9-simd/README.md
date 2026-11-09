# VP9 integer SIMD fallback coverage

Independent GNU/LLVM encoding agreement and AArch64 QEMU result oracle for the
integer families observed in Genshin's CRI Mana VP9 decoder on 2026-09-24.
The reference runner executes ARM instructions; it does not reproduce the
translator or interpreter's arithmetic in Python.

Coverage includes general-register INS at every lane, SHRN/RSHRN and their
high-half forms, SQXTUN/SQRSHRUN, SRSHR/URSHR/SRSRA/URSRA, signed and unsigned
wide arithmetic, signed wide multiply/accumulate/subtract (vector and indexed),
indexed MUL and SQRDMULH, saturating signed/unsigned add/subtract, unsigned
absolute difference/max/halving add/comparison, UADDLP, scalar USHR and ST1–ST4
lane stores. Legal sizes, immediates, source lanes and register aliases are
assembled independently. Eight source states include random bits, zero, all
ones, signed minima at each width and alternating 64-bit extrema.

From the workspace root:

```sh
python3 lineage-waydroid-loongarch64/tests/vp9-simd/generate-oracle.py \
    --work logs/vp9-oracle-new \
    --output lineage-waydroid-23.2/frameworks/libs/binary_translation/runtime/arm64/vp9_oracle.inc
```

Dependencies: AArch64 GNU Binutils, LLVM 20 tools, Clang and qemu-aarch64.
Use `--gnu-prefix`, `--qemu` and `--clang` to select local toolchains.
A privately extracted Binutils/QEMU bundle may also require its library
directory in `LD_LIBRARY_PATH`.

The generated oracle contains 216 families, 1,743 variants and 5,229 encodings,
with 41,832 reference executions. Device tests run interpretation and both JIT
register-mapping modes against the oracle, checking all vector registers,
NZCV, FPSR (including QC), unchanged GPRs and memory. Additional cases check
inactive lanes, sticky flags, mixed cached regions, every observed decoder
opcode and per-store page-fault recovery without premature writeback.

Build `berberis_runtime_arm64_loongarch64_tests` with at most `-j8`, read
`DEVICE.md`, then run `--gtest_filter='*Vp9*'` on the LoongArch64 device.
The existing full correctness and fresh-exec persistent-cache runner remains
applicable. No fixture installs a system library or restarts the application.

New standalone microbenchmark names (existing module and `--benchmark` CLI):
`general_vp9_ins`, `general_vp9_rshrn`, `general_vp9_saturate`,
`general_vp9_narrow`, `general_vp9_multiply`, `general_vp9_sqrdmulh`,
`general_vp9_shift`, `general_vp9_filter`, and `general_vp9_store`.
Use `--interpreter` for interpretation and disable recording only in the
benchmark process with `BERBERIS_FALLBACK_MONITOR=0`.
Instruction throughput does not establish application playback frame rate.
