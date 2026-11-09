# Xiaohongshu JNI hook bridge (2026-09-19)

Xiaohongshu 9.46.1 (9461803, `com.xingin.xhs`, ARM64) now reaches its home
screen on the 4 KiB LoongArch64 host. The login entry responds and opens the
login screen. Two cold launches completed, in 44.910 s and 24.924 s; these are
observations, not a controlled startup performance comparison. Account login,
feed loading and video playback have not been validated.

## Failure and fix

Before the fix, read-only process-memory sampling showed host ART's JNI table
slot 62 (`CallVoidMethodV`) changing from a native ART address to an anonymous
ARM64 dispatch stub. Its literals selected the saved native original or an
entry in the application's `libtiny.so`. The replacement page was not host
executable. The observed execute fault, followed by recursive signal handling
and SIGABRT, explained the startup exit. Sampling did not capture the precise
instruction that wrote the table.

Berberis now gives this package and its colon-suffixed subprocesses a separate,
page-isolated guest JNI table. Before exposing it, it installs a correctly typed,
statically compiled native `CallVoidMethodV` dispatcher in the host table.
Guest pointer changes therefore never transiently expose ARM64 code to host
callers. The dispatcher reads the current guest hook, converts JNIEnv and the
method's promoted varargs into an AAPCS64 stack-only `va_list`, and enters the
normal guest execution path. Saved original JNI addresses retain the existing
guest-to-host JNI trampolines, including the V-to-A argument conversion.

This handles the observed table mutation rather than polling for writes on JNI
return. It does not add host execute permission to guest code or disable JIT.
It is not a general bridge for every JNI hook: host-to-guest forwarding is
implemented for the observed `CallVoidMethodV` entry only. Guest/native table
sharing remains unchanged for other packages.

## Validation and deployment

- Built `libberberis_arm64` and `berberis_runtime_arm64_loongarch64_tests` with
  `-j8`.
- New `NativeJniHooksTest` cases pass 5/5: isolated table/native forwarding,
  zero-argument ARM64 round trip, promoted mixed arguments beyond register
  capacity, restoring the original, and concurrent hook publication.
- Full device runtime suite passes 216/216.
- Both application launches log actual ARM64 `CallVoidMethodV` hook dispatch;
  the original startup failure was not observed. Home and login screenshots
  were checked; no account credentials or consent were entered.
- Android boot completed, effective library hash matched, and the host boot ID
  stayed unchanged. A later diagnostic pause was Waydroid's container freezer;
  showing the Waydroid window resumed it.
- An independent background Instagram process logged SIGILL/SIGABRT during
  validation. That process is outside the new package gate. This result does
  not claim that the system-wide crash log is empty or that Instagram is fixed.

Only the translator library overlay was deployed. Full images and app data were
not replaced. This fix is **not included in the published v0.2.3 images**.

Candidate/effective SHA-256:
`2d47226661be907add0bedaef658909cedc47cd9af632b297c131ef7f223e50a`.

Backup:
`/var/lib/waydroid/deploy-backups/20260919-173045-xiaohongshu-jni/`.
The previous effective library is `libberberis_arm64-effective.so`, SHA-256
`f4645ccd9a8ea4083761c38f656343e11c519fc6ed03d858a3a098c95b7911a6`.
The backup's `no-previous-overlay` marker confirms the previous file came from
the image. To roll back, stop the container and remove only the new
`overlay_rw/system/system/lib64/libberberis_arm64.so` override, then restart the
container and the desktop user's session. Keep the backup and application data.

Local evidence is under `logs/xiaohongshu-20260919/` (diagnosis) and
`logs/xiaohongshu-fix-20260919/` (build, tests, deployment, bounded logs and UI).
