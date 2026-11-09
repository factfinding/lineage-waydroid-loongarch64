# Repository Guidelines

## Project Structure & Module Organization

This workspace ports Android 16 to LoongArch64. `lineage-waydroid-23.2/` is the active repo-managed LineageOS 23.2 / Android 16 tree; the earlier AOSP-only tree has been retired. Architecture work is concentrated in `bionic/`, `art/`, `build/soong/`, `device/waydroid/`, and `frameworks/libs/binary_translation/`. `toolchain-workspace/` contains the reproducible LLVM 21 and Rust 1.88 worktrees, while `webview-workspace/` contains the Chromium WebView worktree. Keep durable manifests, patch queues, helpers, and build documentation in the public `lineage-waydroid-loongarch64/` integration repository. Treat output directories, logs, PID files, archives, and generated objects as build products, not source. The dated runtime status is in `lineage-waydroid-loongarch64/docs/RUNTIME_STATUS.md`. Before operating the local LoongArch64 device, read `DEVICE.md` completely; it records access, deployment, rollback, logging, and test procedures.

## Session Handoff (2026-11-09)

Read `lineage-waydroid-loongarch64/docs/PROJECT_STATE_20261109.zh-CN.md`
first. The last verified deployed backend is native88d (2026-11-03);
this handoff does not claim a fresh device check. Development Git repositories
are authoritative. The older write-through-only backend description below is
historical: unified native emission and recovery are integrated, while several
optimization passes remain experimental or pending. Follow current code and
the dated worklist rather than reintroducing old register/recovery rules.
Keep GPU identity and copy synchronization compensation. Source checkpoints
are local commits; no push or runtime deployment was performed by this handoff.

## Build, Test, and Development Commands

Run Android commands from `lineage-waydroid-23.2/`:

```bash
source build/envsetup.sh
lunch lineage_waydroid_loongarch64-bp4a-userdebug
m nothing
m -j8 libberberis_arm64
m -j8 systemimage vendorimage
```

For repeatable LoongArch64 JIT validation, run
`lineage-waydroid-loongarch64/scripts/run-berberis-microbench.sh`. It runs the
full device correctness suite before collecting JSON and `perf stat` results;
pass `--baseline PATH/benchmarks.jsonl` to fail automatically on regressions.

Use at most `-j8` in WSL2 to avoid memory exhaustion. `/tmp` is cleared on reboot; keep authoritative scripts and logs in this workspace. The product configuration, `system.img`, `vendor.img`, and `libberberis_arm64` are currently build-verified. Deployable images have also reached `sys.boot_completed=1` on the LoongArch64 device.

## Coding Style & Naming Conventions

Follow the style already used by the AOSP subproject being changed. Format C/C++ with the nearest `.clang-format`, Go with `gofmt`, Rust with `rustfmt`, and Blueprint with Soong's `bpfmt -w`. Use four spaces in shell scripts and preserve existing indentation elsewhere. Name architecture directories and Soong keys `loongarch64`; C/C++ guards use `defined(__loongarch__)`. LoongArch assembly uses `$a0`, `$tp`, and similar ABI register names. Prefer RISC-V implementations as the structural reference and generic fallbacks where no LSX implementation exists.

## Testing Guidelines

Add tests beside the owning component and update `TEST_MAPPING` when the test belongs in presubmit. C/C++ tests generally use GoogleTest names such as `FeatureTest.Case`; Go and Rust retain their native `_test.go` and `#[test]` conventions. There is no workspace-wide coverage threshold. Run the narrowest relevant module test, then a product build for build-system, ABI, linker, or architecture changes. Record known unrelated failures separately; the current `kotlinx.serialization` compiler mismatch is not LoongArch-specific.

## Historical Port Notes and Runtime Target (superseded backend details)

The target is Waydroid on a LoongArch64 AOSC host, not bare-metal Android boot. The Waydroid projects are integrated into the Lineage product and the host device is reachable as `ssh la64-device`; Waydroid 1.6.3 has no official `waydroid_loongarch64` OTA, so deployment uses locally built `system.img` and `vendor.img` in `/etc/waydroid-extra/images/`. The host uses LXC 7.0.0 rebuilt with seccomp enabled.

The local SSH aliases are `la64-device` for the desktop user and `la64-root` for direct root administration. Root SSH is already authorized; do not ask the user to run routine privileged diagnostics or deployment commands. `waydroid-container.service` being active does not mean Android is running: inspect both `waydroid status` and `lxc-info`, and start the graphical Waydroid session as user `noctis`, never as root. Do not clear `/var/lib/waydroid/data`, replace both images, or remove deployment backups without explicit user authorization.

Android 16 boots and its native LoongArch64 ART, bionic, system services, WebView, audio, networking, and Mesa graphics have runtime validation. The system advertises `arm64-v8a,loongarch64,lp64d`; ARM64 application libraries run through `libberberis_arm64.so`. Berberis now has a region-based ARM64-to-LoongArch64 Lite JIT with `InterpretBatch()` fallback. The current validated development build caches selected hot guest GPRs in `$s0`-`$s6`, but writes every update through to `ThreadState`; deferred writeback is not safe across signals, faults, helper calls, and generated-code exits. Commit `4f457388` introduced up to five source-only guest SIMD cache entries in LSX `$vr4`-`$vr8`; commit `3bce713e` safely extends this to audited full-width floating-point destinations whose `StoreV()` path writes through to `ThreadState`, while partial and unaudited destinations remain excluded. The same commit moves memory-fault recovery exits out of hot region bodies, compresses nearby guest-PC exits, translates 32-bit `LD1/ST1` lane post-index forms, and adds the runtime `berberis.gear_switch_threshold` property (default 1000). ARM64-to-host callback wrappers use the static CFI-safe trampoline pool added by commit `e401483b`; do not restore anonymous executable libffi closures or an address-search fallback. The primary blockers are remaining interpreter fallbacks, translation performance, broader syscall/signal/JNI correctness, and application protection runtimes that reject Waydroid or Native Bridge environments. Preserve the register rules: `r21` and `$tp` are never allocatable, ART's thread register is `$s8`/`r31`, `$s0`-`$s6` are reserved by the Lite JIT GPR cache, and `$vr4`-`$vr8` are reserved by its SIMD cache when register mapping is enabled.

ARM64 application RenderScript is validated through Berberis. Keep
`config.disable_renderscript=1` for native LoongArch64 processes because the
legacy libbcc stack has no LoongArch64 backend. The framework lazily loads the
ARM64 guest `librs_jni.so` only for `arm64-v8a` applications when
`ro.dalvik.vm.native.bridge=libberberis_arm64.so`; the guest namespace link in
Berberis must continue to expose that soname. The 2026-08-30 minimal APK test
passed `RenderScript.create()`, YouTube 21.34.243 remained alive with an empty
crash buffer, and the device Berberis suite passed 163/163 tests. See
`lineage-waydroid-loongarch64/docs/RUNTIME_STATUS.md` for hashes, limitations,
and the rollback path.

Commit `41264228` additionally lowers both 64- and 128-bit ARM64 `EXT` forms to cache-aware LSX byte shifts; all legal offsets and low-lane behavior have differential coverage. Commit `6c0eafa7` lowers `FADDP V.2S` to LSX while zeroing inactive lanes before addition to preserve floating-point exception behavior.

Commit `c83b7649` adds the standalone LoongArch64 JIT microbenchmark module.
Commit `5f0c728d` makes GPR-cache selection source-aware by collecting exact
loads and stores through the real translator decoder; destination-only guest
registers are no longer cached, while all writes remain write-through. The
2026-08-21 device run passed `145/145` tests and reduced the GPR benchmark's
latency by 17.08% and generated size by 16.41%.

## Commit & Pull Request Guidelines

This is a collection of Git projects, so commit from the owning project rather than the workspace root. Match AOSP history: a short imperative subject (for example, `bionic: add LoongArch64 TLS access`), a body explaining why, and a Gerrit `Change-Id` when required. Keep generated prebuilts separate from source changes. Pull requests or CLs should identify affected projects, describe architecture/ABI impact, list exact tests and build results, link the issue, and include concise failure-log excerpts; screenshots are only useful for Waydroid UI changes.
