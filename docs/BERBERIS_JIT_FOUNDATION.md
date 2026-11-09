# JIT foundation prototype, 2026-09-19

This is the first implementation slice of the
[optimization roadmap](BERBERIS_OPTIMIZATION_ROADMAP.md). It adds compile-time
measurements, a shared decoder for two instruction families, an opt-in integer
IR prototype, and portable hot-region observations. It does not implement the
entire M0/M1/M2 milestones. The experimental IR and hot journal are disabled by
default in the product. On 2026-09-19 the tested Native Bridge library was
deployed to the local device, with integer IR explicitly enabled in its
Waydroid startup configuration. Hot journal collection remains disabled.

This document records that first deployed slice. A later
[general IR expansion](BERBERIS_GENERAL_IR.md) adds direct usage analysis and
mixed-region spans; its validated library now supersedes this first slice on
the device. The whole-region restrictions below describe the first slice.

## Implemented scope

Source paths below are relative to `frameworks/libs/binary_translation/`.

| Component | Implementation |
| --- | --- |
| Shared decode | `decoder/include/berberis/decoder/arm64/integer_immediates.h`, consumed by the existing interpreter decoder, LA64 Lite translator and new IR |
| Integer IR | `lite_translator/include/berberis/lite_translator/arm64_integer_ir.h`, lowered through the existing Lite emitter |
| Compile metrics | `lite_translator/include/berberis/lite_translator/translation_metrics.h` and `runtime/arm64/translator_loongarch64.cc` |
| Hot observations | `runtime/arm64/hot_profile.cc` and integration `scripts/berberis-hot-profile.py` |
| Correctness | `runtime/arm64/integer_ir_loongarch64_test.cc`, `hot_profile_test.cc`, existing decoder corpus, integration `tests/test_berberis_hot_profile.py` |

The shared decoder covers MOVN/MOVZ/MOVK and immediate ADD/ADDS/SUB/SUBS,
including W/X widths, shifted immediates and reserved encodings. Other
instruction families retain their existing decoders.

The IR accepts only a complete straight-line region of at most 256 instructions,
containing wide-immediate moves and **non-flag-setting** immediate ADD/SUB.
The initial profitability gate additionally requires a W-width operation or
MOVK; regions containing only X-width MOVZ/MOVN/ADD/SUB retain Lite. The
write-first control regressed with unconditional IR selection despite a large
reduction in code size. Keeping its in-place arithmetic also regressed; neither
variant is enabled for that subset.
It represents constants, 16-bit insertion and immediate addition, retaining each
guest PC, width and SP/ZR role. Constant propagation folds known operands,
including W-register zero extension and unsigned arithmetic wraparound.
Every architectural write still goes through the existing write-through stores.
The emitter reuses a temporary holding the same constant across adjacent
constant nodes and omits redundant zero extension for already masked constants.
Nonconstant nodes invalidate that temporary knowledge. This does not cache a
dirty architectural register or defer a state write.
Any branch, memory access, helper or unsupported instruction selects the existing
whole-region Lite path. No constants flow across a backedge or alternate entry.

Runtime IR selection is limited to the mapped hot upgrade tier. Cold interpretation,
baseline compilation, code publication and invalidation follow the current paths.
This is not SSA, multi-block optimization, a new register allocator, or deferred
state writeback. The register-usage analysis still emits temporary machine code;
eliminating that work is a later implementation step.

## Configuration and measurements

Configuration is read during process initialization; use fresh test processes.
Standalone environment variables take precedence over Android properties.

| Environment | Android property | Purpose |
| --- | --- | --- |
| `BERBERIS_INTEGER_IR=1` | `berberis.integer_ir=1` | Opt into the restricted IR during hot upgrades |
| `BERBERIS_PROFILING=1` | `berberis.profiling=1` | Existing profiling switch; now also enables compile-stage counters |
| `BERBERIS_HOT_PROFILE_DIR=/existing/private/dir` | `berberis.hot_profile_dir` | Independently opt into hot-region observations |

`compile-stats` log entries distinguish tier 1 and tier 2, with attempts,
successful installations, wall-clock nanoseconds for lookup/locking, IR decode,
IR optimization, register analysis, emission, installation, hot-profile capture,
and total translation handling. Counters are per host thread and tier, logged at
powers of two in attempts or successful installations. Each entry is a cumulative
snapshot: do not add successive entries,
and do not assume the final partial interval was flushed. `lookup_ns` includes
lookup and locking together, not just lock wait. Failed attempts and prefix
retries contribute to stage totals. Legacy decoding remains inside analysis and
emission timing; `decode_ns` currently isolates only the new IR pass.
Installation measures code-pool installation and its existing perf-map work;
cache publication and other bookkeeping remain in the total's residual.
Emitting the aggregate log is outside `total_ns`. Forked children reset inherited
thread-local aggregate counters on their first sample.

Disabled counters perform no clock reads. Neither these timers nor the hot
journal add work to every generated instruction. Existing self-profiling and
diagnostic counters remain as before. Whole-game profiling overhead and current
match-loading attribution have not yet been measured for this candidate.

## Portable hot-region observations

A successful mapped hot upgrade can append one record to
`hot-v1-<pid>.tsv` in the explicitly configured existing directory. Records
contain a backing-file path, file offset and the observed ARM64 bytes; they do
not contain an absolute guest PC or executable host code. The collector accepts
readable, executable, non-writable, non-deleted file mappings only, with the
entire region inside one mapping. A bounded `process_vm_readv` tolerates a
mapping disappearing during capture. Records are hints, not a compilation
snapshot or an invalidation/versioning mechanism.

Each journal is capped at 4 MiB, uses a nonblocking append lock, rejects symlinks
and nonregular files, and opens/closes its descriptor per append. Contention,
unavailable source bytes or storage failure may lose observations without
failing translation. A fork writes under its new PID. Directory creation,
permissions and retention are the caller's responsibility: the per-file limit
does not bound accumulation across many processes. In particular, do not leave
collection enabled indefinitely. No application-private directory is selected
or created automatically.

The offline tool takes an explicit JSON mapping from Android backing-file paths
to local ARM64 ELF copies, verifies the observed bytes against each source,
hashes the complete ELF and produces versioned JSON. Protected/decrypted code
whose live bytes differ from its file is rejected. Whole-module hashes reject
updates even when the observed region itself is unchanged. Offset bounds,
record limits, truncated entries, source changes during processing and profile
schema are checked. Output uses an atomic replacement.

Raw journals do not capture a full-module identity at observation time. Keep
matching ELF copies when collecting them: matching region bytes alone cannot
prove that unobserved portions of a file were unchanged since collection.
The full-module change check applies to the finalized JSON profile, not
retroactively to the raw observation. A runtime profile consumer will need a
strong module-generation identity before changing compilation policy.

```bash
python3 scripts/berberis-hot-profile.py build \
    --journal hot-v1-1234.tsv hot-v1-5678.tsv \
    --module-map module-map.json --output hot-profile.json
python3 scripts/berberis-hot-profile.py verify \
    --module-map module-map.json --profile hot-profile.json
```

An `observations` count counts collected upgrade records, not executions or
cycles. The runtime does not consume this JSON yet. Module load matching,
executable-segment validation, profile-guided warm-up, generation IDs,
relocatable machine-code persistence and AOT are subsequent work. APK-backed
direct mappings and anonymous/self-modifying code are outside this MVP.

## Validation and performance

Local raw evidence is in `../logs/jit-foundation-20260919/` relative to this integration
repository. The pre-change library/test/benchmark binaries and initial working
tree diff were preserved there before implementation. Existing uncommitted
application compatibility fixes were retained.

The standard regression workflow is:

```bash
scripts/run-berberis-microbench.sh --skip-build \
    --output ../logs/jit-foundation-20260919/candidate/device \
    --baseline ../logs/jit-foundation-20260919/baseline/device/benchmarks.jsonl
```

Two additional explicit microbenchmarks, `integer_ir_constants` and
`integer_ir_live_inputs`, exercise constant propagation and unknown inputs.
The benchmark accepts `--integer-ir`; it also reports compile stages and IR
region/fold counts. These cases are outside `--benchmark all` so the existing
23-scenario baseline remains comparable. A synthetic speedup is not a measured
improvement to 金铲铲之战 loading.

Device correctness reached **239/239** tests. New coverage includes 80 randomized
64-instruction regions compared with both an independent integer model and the
interpreter, mapped/unmapped and IR on/off combinations, every prefix of the
SP/ZR/constant-temporary sequence, backedges, invalid encodings, and the
wide-only profitability fallback. Host decoder checks pass **18/18**, including
**48,032 encodings with zero misdispatches**; nine targeted existing host
move-wide frontend tests and seven offline-profile tests also pass.

The first comparison of separately built old/new benchmark programs exceeded
the 3% threshold on several sub-nanosecond controls. An evidence-only harness
then linked the pre-change Lite source and candidate backend into **one binary**,
selecting the compiler before the shared timing loop. The 23 existing scenarios
produce byte-identical unrelocated code under IR-off; five alternating rounds
on CPU 0, 10,000,000 iterations per scenario, pass the 3% latency/size gate.
The worst positive median difference in that control run was 1.26%; sizes did
not change. The raw failed comparisons are retained; they are not evidence of
a generated-code regression once harness layout is held constant.

After the profitability gate, five alternating IR-on/off runs in that same
harness give these medians (each scenario contains 64 guest instructions):

| Scenario | IR off → on, ns/guest | Execution change | Host bytes | Compile time, µs |
| --- | --- | --- | --- | --- |
| `integer_ir_constants` | 0.4642 → 0.3057 | −34.14% | 1432 → 920 | 59.19 → 68.18 |
| `integer_ir_live_inputs` | 0.4299 → 0.3273 | −23.87% | 1116 → 860 | 59.84 → 70.79 |
| `cache_write_first` (Lite retained) | 0.3291 → 0.3289 | −0.06% | 1020 → 1020 | 55.11 → 66.66 |

All IR-on/off checksums agree. The second scenario has zero constant folds;
its gain comes from direct use of cached source operands in IR lowering.
Compile times include first-translation setup and timing overhead; they are
not steady-state optimizer-only costs. The extra decode also costs time when
IR rejects a wide-only region. This is why the prototype remains opt-in and
limited to hot upgrades. Neither application coverage nor a match-loading
speedup has been measured for it.

Evidence directories: `ab-control/` contains the dual-backend build helper
outputs, correctness and code-identity runs; `ab-paired/` contains the default
path control; `ab-gated/` contains the final IR comparison. Intermediate
`paired/`, `ab-paired-final/` and earlier logs include rejected experiments.
Runtime smoke logs confirm cold compilation, hot upgrading and portable file
offset capture across processes with different guest mapping addresses.
Offline tests cover source changes outside the hot region, modified/decrypted
live bytes, malformed/truncated records and atomic output replacement.

## Final build and deployment state

The final build of `libberberis_arm64`, the runtime tests, microbenchmarks,
`systemimage` and `vendorimage` succeeded with `-j8`. The final Soong-built
device test executable passes **239/239**; the standard benchmark workflow
also completes all 23 scenarios and their perf-stat captures. The complete
EROFS system image extracts successfully, and its embedded Native Bridge
library matches the newly installed build-tree library byte for byte.

| Local artifact | SHA-256 |
| --- | --- |
| `system.img` | `6a821d060dfeee7cc0188a0693b53594f5bfbf4cfec595162603f70d4e853f58` |
| `vendor.img` | `7e9894f7095937cdc941cc8eed0ade352f79a6b8f9fbba9b915dee0349d0f668` |
| `libberberis_arm64.so` | `594d6e0d57243bd531022e3f3ffa52111e226c976c15d12bafc2a3e119f8cd8e` |
| Runtime tests | `a2fdeaee553b50da3692969d3b23f210ea5e2bf0bf03b0bc66262d77f800e8a8` |
| Microbenchmarks | `4f08bebd3ba2b29a839854b8a34ea92ce76035b5f8d51a3f49a871884d631095` |

Final runtime smoke tests with IR/profiling enabled log both tier-1 installation
and tier-2 IR installation. Their guest mappings start at `0x7fffb6c10100` and
`0x7fffd97bf100`; both capture file offset `0x100` and identical 256-byte ARM64
regions. Profile capture in those two runs costs about 0.318–0.327 ms per
observation, separate from code installation. Logs and checksums are under
`../logs/jit-foundation-20260919/final/`.

The subsequent user-authorized deployment at approximately 21:26 +08:00 on
2026-09-19 installed the library above through the writable system overlay.
Both `/var/lib/waydroid/waydroid.cfg` (`[properties]`) and the cached
`waydroid_base.prop` now contain `berberis.integer_ir=1`; the generated
`waydroid.prop` and Android `getprop` confirm the setting after restarting
Waydroid. The source/product default remains disabled. Existing Lite mode,
other properties, full images and Android data were preserved.

Android reaches `sys.boot_completed=1`, and the effective
`/system/lib64/libberberis_arm64.so` matches the candidate hash above.
The post-deployment runtime suite passes **239/239** with the device property
enabled. The host remains on 4 KiB pages, with unchanged boot ID
`8f1ca1a8-eacb-4ebb-b2e5-deb720aeaf9f`.

A separate ARM64 ELF smoke test executes through the installed, dynamically
linked `/system/bin/berberis_program_runner_arm64`. It checks 1,200 iterations
of 64 additions against 76,800. With no IR environment override, the device
property produces a tier-2 installation with `ir_regions=1 ir_insns=64`;
the `BERBERIS_INTEGER_IR=0` control produces `ir_regions=0`. Both exit zero.
Only these short-lived probe processes enable diagnostic profiling and use
a gear-switch threshold of 16 and a region limit of 64. Global profiling and
hot-profile collection remain disabled. This verifies the deployed shared
library and property path in addition to the statically linked unit suite.

金铲铲之战 cold launch returns Activity Manager `Status: ok`. At 21:31:29
+08:00 its PID 4699 remains alive, `ApolloZGame` is resumed, and process maps
show the deployed `/system/lib64/libberberis_arm64.so`. The Android crash
buffer is empty. This is a startup check, not a completed match-loading or
gameplay test; the Activity Manager launch duration is not game load time.

Deployment evidence, including the smoke source and logs, is in
`../logs/jit-ir-deploy-20260919-212407/`. The pre-deployment library and all
three Waydroid property/configuration files are backed up at:

```text
/var/lib/waydroid/deploy-backups/20260919-212407-jit-integer-ir/
```

To fully roll back, stop the `noctis` Waydroid session and container service,
restore `libberberis_arm64.so` from this exact directory to
`overlay_rw/system/system/lib64/` and restore `waydroid.cfg`,
`waydroid_base.prop` and `waydroid.prop` to `/var/lib/waydroid/`. Restart the
container service and the graphical session as `noctis`, then verify the old
library hash
`a480a6af1e01dd250f78aca8673ab0e5b64393c074fe54f0006401d39a21c655`
and the absent IR property. To disable only IR while retaining the new library,
set `berberis.integer_ir=0` in both startup configuration files and restart
Waydroid; a one-off `setprop` is insufficient for already initialized processes.

The local full images remain build-validated experimental artifacts and were
not deployed or published. Application A/B measurements must establish region
coverage, compilation cost and user-delimited loading time before enabling
IR by default for the product.
