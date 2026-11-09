# LoongArch64 native stack unwinding

Implementation and validation date: 2026-09-25. The candidate was subsequently **deployed at 15:25:45 CST**; see
[deployment and rollback](UNWINDSTACK_DEPLOY_20260925.md). The validation below
describes the pre-deployment stage.
The active Berberis library remains build ID `10f5ced967cfe2984b2cc207b1149029`.

## Problem and change

An Antutu UX ANR triggered ART's native stack dump. `Regs::CurrentArch()` had no
LoongArch case and called `abort()`; debuggerd's fallback reporter hit the same
function and aborted recursively. The saved system_server core contains this
complete chain. See [the diagnosis](ANTUTU_UX_DIAGNOSIS_20260925.md).

`system/unwinding` now supports LoongArch64 architecture selection, ELF machine
identification, register import from local execution, Linux NT_PRSTATUS and
ucontext, fixed-width instruction PC adjustment, signal-trampoline recovery,
64-bit ART JIT/DEX debug descriptors, register display and offline snapshots.
The local assembly stores GPRs r0–r31 at their DWARF indices, including tp/r2,
r21 and ART's s8/r31. PC is separate from the 32 GPRs: DWARF register 32 is f0,
so treating it as PC would corrupt the interpretation of FP unwind rules.

Linux register imports use the full 360-byte user_pt_regs. Signal frames use
siginfo (128 bytes), ucontext's aligned mcontext offset (176 bytes), and the
kernel's `ori a7,zero,139; syscall 0` trampoline. Failed/short memory reads leave
register state intact. Floating-point/vector state is not needed for native
call-stack traversal; its CFI save rules must not alias PC.

The heap profiler's wire format now explicitly carries the separately stored
PC. Its reader constructs LoongArch registers; enum switches for its unsupported
frame-pointer-only mode remain explicitly unsupported. This change does not
implement a new LoongArch perf-event register parser.

## Validation

- Host x86_64 complete libunwindstack suite: **1,081 passed, 13 skipped**, zero
  failures (1,094 total).
- LoongArch device complete suite: **1,092 passed, 6 skipped**, zero failures
  (1,098 total). This includes native local/remote/thread unwinding, real signal
  frames, kernel/bionic ABI layout checks and the new DWARF/register tests.
- The first full device run lacked links declared by the offline fixture
  `links.txt` files. Seven ARM64 offline cases failed. Preparing those fixture
  links on the host made all seven pass; the subsequent complete device run
  also passed. No expected results or tests were disabled.
- An isolated ART process received SIGQUIT three times and wrote three complete
  Java/native traces, remained alive and exited normally. This was validated
  both with the existing ART binary and with rebuilt ART; the latter is the
  final integration candidate. Rebuilt ART trace files contain native
  `art::DumpNativeStack` frames and `UnwindSigquitProbe.main`.
- A separate native shell sent itself SIGABRT under `no_new_privs=1`. The
  candidate linker fallback produced a LoongArch tombstone with registers and
  eight symbolized frames, then terminated from the intended SIGABRT. There was
  no recursive-handler abort.

The integration probes use a private clone of the container mount namespace.
Only probe processes load candidate files. Live zygote/system_server remained
7200/7286, the active linker and libraries retained their hashes, and fallback
monitoring remained enabled. No application data, fallback records, persistent
cache, images or deployment backups were cleared.

The broad module build initially requested host i686 dependencies and failed on
an existing Rust std/core toolchain-version mismatch. Explicit device and host
x86_64 targets built successfully. `systemimage` and `vendorimage`, including
rebuilt ART, linker, heapprofd, its client and traced_perf, built successfully;
the final Ninja validation exited 0 (`product-final.log`). Image SHA-256 values
are in `image-sha256.json`; neither image was deployed.

The aggregate Perfetto unit-test build was stopped after the affected objects
compiled, to avoid building thousands of unrelated trace-processor sources.
The two upstream test objects (`unwinding_unittest` and
`frame_pointer_unwinder_unittest`) were linked with their existing Soong support
objects and libraries into `perfetto_unwind_tests`. All **11 device tests passed**,
including the new wire-register check, local PC capture, stack overlay,
DoUnwind/reparse and existing frame-pointer tests. This is a focused test run,
not a complete Perfetto suite. Exact inputs, link command and the reproduction
script are preserved in `perfetto-link-inputs.txt`, `perfetto-focused-link.sh`
and `link-perfetto-focused.py`.

## Candidate and deployment scope

Frozen artifacts and hashes: `logs/unwindstack-la64-20260925/candidate/` and
`candidate-sha256.json`; product-to-candidate paths and hashes are in
`deployment-artifacts.json`. Candidate build IDs:

| Artifact | Build ID |
| --- | --- |
| system libunwindstack.so | 17fcbdbf3a7b0f0111f0c6576b338641 |
| ART APEX libunwindstack.so | 3a4b96e158e05692559d594af4fbaa02 |
| runtime APEX linker64 | 7fc09b03f36369e66fb732de5236137a |
| bootstrap linker64 | 385e902b7f3823d3ad593e1ba7ef8883 |
| runtime crash_dump64 | 26acc09b7bb51d193ae500e8778ae9f2 |
| rebuilt ART libart.so | 812aced159a24ee835701036acddd262 |

Deployment must account for both shared-library copies and the unwinder linked
statically into linker64. It must also include rebuilt users of inline
RegsGetLocal/AsmGetRegs, notably ART's BacktraceCollector and the heap profiler
client/server. Replacing only `/system/lib64/libunwindstack.so` is insufficient.
The product build handles dependent binaries; a partial overlay must be planned
against the actual deployed APEX layout, with explicit backups.

This fixes the diagnostic crash path. It does not identify or fix the original
UX animation/main-thread slowdown, and no claim is made that Antutu now finishes
its full benchmark. Once deployed, the repaired stack collection can help
investigate that separate performance issue.

## Reproduction and evidence

[Integration probe instructions](../tests/unwindstack/README.md). New unit tests
are in `system/unwinding/libunwindstack/tests/RegsLoongArch64Test.cpp` and are
covered by the existing libunwindstack presubmit TEST_MAPPING entry.

Evidence directory: `logs/unwindstack-la64-20260925/`. Key logs are
`host-full.log`, `device-full-final.log`, `device-offline-retry.log`,
`art-sigquit-final.log`, `art-sigquit-final-logcat.txt`, `art-final-dumps.tar.gz`,
`native-abort-logcat.txt`, `diagnostic-dumps.tar.gz`, `perfetto-focused-device.log`,
`product-final.log`, and `live-final.txt`.
Source patches, copies and hash manifests are saved there for both owning
projects. No commit or push was made; existing work in other projects is retained.
