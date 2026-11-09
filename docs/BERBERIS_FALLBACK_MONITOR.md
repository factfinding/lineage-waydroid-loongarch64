# ARM64 interpreter fallback monitor

Current library overlay: 2026-09-25 at 11:32:56 CST, with the
[remaining SIMD batch](BERBERIS_SIMD_TAIL_COVERAGE_20260925.md).
SHA-256: `7344d01db2274207f77bc5b3870cf49a19ece49a4e7ff850c577f3e777179278`; build ID: `91761299673d782e25660e8279772305`.
The previous library and 37 profiles were archived and hash-verified; existing
profiles were retained on device. Filter by build ID before analyzing new gaps.
All-app monitoring is on. The installed-library/live-property ARM oracle matches
QEMU and records no fallback on any of its 2,988 distinct covered opcodes, with
zero drops. Historical FRINTX-unsupported expectations below apply to older builds.
The new baseline contains 10 current-build processes across 7 packages, only
SVC/DC/BRK evidence and zero drops; no Genshin profile on the new build yet.
See the [handoff](WORKSPACE_HANDOFF.md) for paths and validation limits.

## Monitor v2 introduction (2026-09-24, 16:17 CST)

The general-instruction library replaces the earlier v1 library and introduces
v2 profiles. V2 filenames are `fallback-v2-{0..3}.bin`, with 65,536
slots and a 320-byte header: 4,194,624 bytes per file, at most about 16 MiB per
app-private directory. Existing v1 files are retained (up to about 20 MiB total
during coexistence), and the collector/reporter accepts both versions.

Only actual JIT rejections, cached interpreted batch entries, or explicitly
interpreter-only execution can admit a new instruction word. Later observations
of an admitted word count normally, including cold/companion occurrences.
Unadmitted cold/companion events increment `skipped` separately; they cannot
consume slots. Counts start at admission and remain lower bounds. `dropped`
tracks evidence events lost to the bounded table/probe/publication limits;
`skipped` must not be presented as evidence overflow. New full-word hashing
reduces clustering, but the table is still finite and has no eviction.

The installed-system-library dispatcher check records all 10,000 FRINTX
attempts through the live property, with the expected build ID and zero drops.
The post-deployment correctness and cross-exec tests pass. Backup and full v2
validation are recorded in [the general coverage report](BERBERIS_GENERAL_COVERAGE_20260924.md).
The controls below apply to both versions; subsequent v1 format and validation
sections describe the earlier deployment.

## Controls

After deploying a monitoring-capable library and restarting Waydroid once:

```bash
python3 scripts/berberis-fallback-monitor.py start
# Or select one package:
python3 scripts/berberis-fallback-monitor.py start --package com.miHoYo.Yuanshen

# Run applications normally, then export while recording remains enabled:
python3 scripts/berberis-fallback-monitor.py collect --output ../logs/fallback-session-001

# Stop only when the recording session should end:
python3 scripts/berberis-fallback-monitor.py stop
```

The live Android property is `berberis.fallback_monitor`: empty/`0` means off,
`1` means all ARM64 applications, and an exact package name selects that app.
It is off by default and is not a persistent property. No JIT, IR or machine-code
cache setting is changed. `start` rejects installed libraries without this
feature. The helper uses the authorized root SSH/LXC connection from `DEVICE.md`.
Check this property after a Waydroid restart and re-enable it when continuing
the user's recording session. Exporting does not require disabling it.

Existing processes can start recording without restarting. The property is
checked on the first interpreter batch, every 64 subsequent batches per thread,
and at compilation rejection. Active recording also checks before subsequent
batches, so disabling does not wait for the next 64-batch poll. A batch already
in progress can finish recording. There is no wall-clock activation deadline
for a thread that rarely enters the interpreter. For a complete startup
capture, enable monitoring before launching the application.

Standalone tests may use `BERBERIS_FALLBACK_MONITOR=0/1` and an existing private
`BERBERIS_FALLBACK_MONITOR_DIR`. An environment override is fixed for that
process and takes precedence over the live property.

## Evidence and interpretation

Records use the **complete original 32-bit ARM64 word**, a sample guest PC,
application identity, process identity and the translator's ELF build ID.
Different operand widths/registers/immediates are not guessed from a coarse
opcode mask. The exporter produces `report.json` and `instructions.csv`, with
LLVM disassembly for each exact word. Relative branch targets in this offline
disassembly use synthetic addresses; the original PCs are separate fields.

Each word has distinct counters:

| Counter | Meaning |
| --- | --- |
| `interpreted` | Instruction attempts observed before decoding in a runtime interpreter batch, including attempts that fault |
| `jit_rejections` | The region translator returned failure at this word, including a rejected suffix after a usable prefix |
| `cached_entries` | A JIT-enabled batch began at a translation-cache entry already marked interpreted |
| `cold_entries` | A JIT-enabled batch began at an entry still marked not translated |
| `interpreter_only` | Attempts made while the runtime was configured without JIT |

The first two kinds of fallback evidence receive ranking priority. A hot
unsupported entry installed before recording began still contributes
`cached_entries`. Supported instructions executed alongside it in the same
batch are counted, but are not automatically labeled unsupported. Cold-entry
counters count batch entries, not every cold instruction in a batch.

These are frequency counts, **not CPU-time attribution or proof of a missing
instruction implementation**. A JIT rejection can depend on region/tier
constraints. A supported instruction can also take a semantic slow path, for
example a NaN case. Before implementing a family, independently verify its
encoding, current lowering support and semantics, then use differential tests.
Direct calls to the single-step `InterpretInsn` utility are outside this runtime
batch monitor.

## Storage and overhead

Profiles live under the application's private
`code_cache/berberis-fallback/fallback-v1-{0..3}.bin`. Each process owns one
1,048,832-byte shared mapping with 16,384 instruction slots. A quarter of the
slots are reserved for rejection/cached-entry evidence so one-shot cold startup
code cannot occupy the entire collector. Lookups are bounded to 128 probes;
capacity, collision and in-progress-publication losses increment `dropped`.
Brief concurrent collector initialization can also skip a batch before its
mapping is available.

At most four files (about 4 MiB) are retained per app-private directory. Active
owners hold nonblocking file locks; a fifth concurrent collector is skipped.
Closed slots can be reused by later processes, so export periodically rather
than treating the on-device directory as an unlimited history. Symlinks,
multiply-linked files and files owned by another UID are refused. Initialization
failure logs one message and requires restarting that process to retry.

Counter updates reach shared file-backed pages without a logcat line or a disk
syscall per instruction. They survive ordinary application exit/crash and can
be exported while the app runs. Kernel writeback is asynchronous: this is **not
a guarantee that the last events survive a host reset or power loss**. Snapshots
contain individually atomic counters, not a transaction across the entire table.
Repeated exports of the same cumulative process profile are deduplicated by
the offline reporter; different translator builds remain separate.

No monitoring worker thread is created. The disabled path keeps the original
interpreter-call ABI and an uninstrumented loop, with an amortized live-switch
check. Recording itself has measurable overhead, especially on dense fallback
loops; use it for diagnostic sessions and disable it for performance comparisons.
Fork children release the inherited collector and obtain their own. If fork
returns inside an observed batch, the rest of that copied batch is not recorded;
the next batch acquires the child collector. CLONE_VM
process children bypass the parent collector using the actual kernel PID.

## Reproducible validation

```bash
python3 tests/fallback-monitor/test_report.py
python3 tests/fallback-monitor/run-device.py --output ../logs/fallback-smoke-001
python3 scripts/run-berberis-persistent-cache.py --output ../logs/fallback-correctness-001
```

The isolated ARM64 ELF executes FRINTX 10,000 times and verifies its arithmetic
result and loop count. The monitor must report exactly 10,000 interpreted
FRINTX attempts, real JIT rejection and cached-entry evidence, zero dropped
events, and no rejection attributed to the supported ADD companion. Running
with monitoring disabled must create no profile. The test does not deploy a
library or change app settings.

Device tests additionally cover live toggling, package exclusion, concurrent
counters, all-bit-pattern keys, storage saturation/reservation, file ownership,
fork isolation and unchanged interpreter results. Host tests cover malformed
files, incomplete publication, snapshot deduplication, build separation and
decoding of the original XTN/UCVTF/LD2 words.

Implementation and performance evidence is kept in
`logs/fallback-monitor-20260924/` in the workspace.

Final candidate validation:

- 880 ordinary device tests passed, including nine monitor tests; the separate
  fresh-exec cache-reuse test also passed (881 distinct cases).
- Five host reporter tests and the isolated ARM64 fixture passed. The latter
  retained all 10,000 FRINTX attempts after process exit, with no dropped events.
- Library, tests and microbenchmark builds passed with `-j8`; product
  configuration (`m -j8 nothing`) passed.
- Three alternating rounds over eight general workloads passed all checksums
  and the 3% cache-disabled steady-state gate. Changes range from -0.53% to
  +0.40%; warm steady-state comparisons range from -0.73% to +1.21%.
- A separate CPU-0-pinned loop containing two million FRINTX fallbacks measured
  333.024 ms on the deployed baseline, 336.293 ms with the final monitor disabled
  through the ordinary property path (+0.98%), and 754.794 ms while recording
  (+124.45% versus disabled). These are medians of five alternating runs using
  guest monotonic timestamps. This deliberately dense workload shows why
  recording should be disabled for performance measurements.

An initial implementation slowed the disabled dense-fallback case by about
20%. That version was not deployed. The final version preserves the original
interpreter-call ABI, avoids monitor TLS lookups, and reuses one existing batch
state lookup while amortizing property checks.

## Deployment, 2026-09-24

The initially validated candidate was `a4040987353941fe729af7e4ff6b43c57805f7d715adc2950333e4487d54cd1a`
(build ID `f96ba38d088e23cd05530d42ce9ad7ab`). Its performance comparisons above
remain in `final-workloads/`; exact artifacts are in `candidate/`.

Deployment review found a stale observer after a true fork inside an active
interpreter batch: the child hook had unmapped its inherited collector, but
the copied observer still pointed to that collector object. The strengthened
fork test reproduced a child SIGSEGV with the old code. A null-mapping guard
now skips the remainder of the copied batch. The disabled path is unchanged.
The complete 880-test suite, separate fresh-exec cache test, five reporter tests
and 10,000-iteration ARM64 monitor fixture pass again, with zero fixture drops.
Evidence: `logs/fallback-monitor-20260924/deploy/fork-before.log`,
`fork-fix-validation/` and `fork-fix-e2e/`.

Final library SHA-256:
`bf493a7b094da81511e0fa2ac4cda3a495788f4a16a62db414e823a194273add`;
build ID `a3f710d92215b4909d0b8f6be04ba5ff`.
The 13:46 CST deployment installed this library in the overlay; no full image
was rebuilt/replaced and no application data was cleared. Final artifacts are
in `logs/fallback-monitor-20260924/deploy/fork-safe-candidate/`.

Rollback to the preceding SIMD-only library is available at:
`/var/lib/waydroid/deploy-backups/20260924-133205-fallback-monitor/libberberis_arm64.so`
(SHA-256 `9804f691a4da28da4814323d00a66ed591f512c47fccc33986aea0ad1082e2f1`).
The intermediate monitoring library is also preserved in
`/var/lib/waydroid/deploy-backups/20260924-134640-fallback-monitor-fork-safe/`.

During the first deployment, a launcher ANR started at 13:33:36, before
recording was enabled at 13:34:00. At 13:34:26 system_server aborted; its core
shows `unwindstack::AndroidLocalUnwinder::InternalInitialize` calling
`unwindstack::Regs::CurrentArch`, whose current source has no LoongArch branch
and calls `abort()`. The crash reporter repeats the same abort. This is the
previously documented native stack-unwinding gap, not a translated instruction
at the crash PC. The original launcher ANR trigger remains unproven. Android
restarted its framework; the host boot ID did not change. The separate fork
observer bug above was reproduced in an isolated test, not in system_server.
Core backtraces and logs are in `deploy/system-server-gdb-root-cause.txt`,
`deploy/all-after-restart.txt` and `deploy/host-event.txt`. The native diagnostic
limitation is not repaired by this library-only deployment.

The final monitoring library has produced profiles with build ID
`a3f710d92215b4909d0b8f6be04ba5ff` for nine applications in the first snapshot,
including the main and push-service processes of `com.tencent.jkchess`.
The first final-build game snapshot has dropped events due to the bounded
table; it is useful hotspot evidence, not a complete execution census.
Mixed snapshots also retain older-build profiles, which the reporter keeps
separate. The first snapshot is in `deploy/final-records-1/`.

Final verification also captured background Instagram fatal-signal reports.
Their relationship to monitoring is unproven; older crash-report files are
mentioned in the app's logs, but this deployment did not perform a controlled
Instagram comparison. Do not treat a successful game monitoring check as
validation of every installed application. See `deploy/fork-safe-live.txt`.

At 13:51 CST, final verification reports `sys.boot_completed=1`, monitor `1`,
IR `1` and code cache `1`, with the expected mounted library hash. system_server
PID 454 stayed unchanged through the check; game PID 3920 stayed alive for more
than two minutes after launch. Two exports of that same game process show
interpreted attempts increasing from 32,932,407 to 40,164,735 and JIT rejections
from 2,381 to 2,847. These are observed counts, not unique missing instructions.
The host boot ID remains `10d5121f-9738-4b42-ba33-762bf10034c3`.
Monitoring is left enabled for all ARM64 apps; a Waydroid restart resets the
nonpersistent switch. Evidence: `deploy/final-status.txt`, `final-records-2/`
and `final-game-counter-growth.json`.
