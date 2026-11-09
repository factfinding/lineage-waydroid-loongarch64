# LoongArch64 unwinder deployment — 2026-09-25

Installed at **15:25:45 CST**; final state checked at **15:28:47 CST**.
This is an overlay update of two APEX packages and six system files. The system
and vendor images were not replaced. Berberis remains SHA-256
`b54600f6da72eb100413d6aced7d56eff47c17af1322adab1a1ae2356fae3bcd`.

## Installed files

The actual device uses packaged APEX files mounted from loop devices, not
flattened APEX directories. The new package public keys match the installed
packages. Extracted payloads match the validated candidate library hashes.

| Overlay path below `/var/lib/waydroid/overlay_rw/system/` | SHA-256 |
| --- | --- |
| system/apex/com.android.art.apex | fd8fca9fa2191f4f7bc9a21318819fab12a5a209f324a5a39d0a9622d6c7ad9e |
| system/apex/com.android.runtime.apex | d2d85ef70fabf328dd4653566e91d817f5f78680734d40f1a23a69a2ae3f3d05 |
| system/lib64/libunwindstack.so | 9309f62f83cd3341ad46920594d6186dfb4d5fe59fcda3d7028bfaa468408fe0 |
| system/bin/bootstrap/linker64 | 236e006fff1d32709923217fbdcc35e10cf9e6604b9a2d499544ec34ced01dd0 |
| system/bin/unwind | 64d17f176a13c8ef6bc5c8094baba2158e24c26532c1996fc0a3ba12c31bfafd |
| system/bin/heapprofd | 8f3e0a89ed3492d2d6ffd180b6710d2be9ca9d19c22bd4d0e2c884beafb29388 |
| system/lib64/heapprofd_client.so | 06fda3d72aef488a3057a7dd8df8391e589ab51efc829e556d0f95f68d9b07f6 |
| system/bin/traced_perf | 46c170f226080462f0767ef2c2790086dfa8e7dc605e4089e33a6c1cb6c4f42f |

Compared with the previous mounted payload, ART changes only libart.so,
libsigchain.so and libunwindstack.so. Runtime changes only linker64,
crash_dump64 and libc_malloc_debug.so. The `unwind` CLI is newly installed;
the first preflight detected its absence and stopped before any live changes.
The final installer handles that explicit new file.

## Validation after deployment

- Graphical session/container RUNNING, `sys.boot_completed=1`.
- Container PID 99855; zygote/system_server 207/455 remained stable through tests.
- All eight installed files and all ten original candidate paths match their
  expected hashes. Framework maps resolve the new ART/unwinder/linker files.
- Complete device unwindstack suite: **1,092 passed, 6 skipped, zero failures**,
  using installed libraries without a staged `LD_LIBRARY_PATH`.
- Perfetto focused suite: **11/11 passed**, using installed libraries.
- ART process 6550 received SIGQUIT three times, wrote `trace_06` through
  `trace_08`, printed three ALIVE markers and PASS, and exited 0. Each trace
  contains `UnwindSigquitProbe.main` and native `art::DumpNativeStack` frames.
  No candidate bind mounts were used. An initial invocation lacked Android
  environment variables and did not run the probe; the recorded final helper
  supplies them explicitly, along with the live zygote boot classpath.
- Translation mode remains lite-translate-or-interpret; integer IR, persistent
  code cache, prewarm and fallback monitor all equal 1. The monitor was restored
  after the restart. No fallback files, app data or persistent caches were cleared.
- Host boot ID remains `5ba34642-d7af-43a4-b858-99e1ad2e5862`.

The crash buffer is **not empty**: Instagram's boot receiver started process
6167 and logged its previously known `setjmp checksum mismatch` at 15:28:21.
The framework remained alive; this deployment does not fix that independent
issue. No recursive signal-handler abort was observed in the captured final
main/system/crash logs. Antutu UX was not rerun, so its lag is not declared fixed.

## Backup and rollback

Exact backup directory:
`/var/lib/waydroid/deploy-backups/20260925-152545-unwindstack/`.
It contains seven previous effective files, any previous upper-layer overrides,
and a manifest describing all eight paths, including the newly added CLI.
The downloaded `backup.tar.gz` was verified against the saved hashes.
Earlier deployment backups and images are retained.

The exact rollback helper is saved as `rollback.py` in that directory and in
local evidence. It verifies that the current overlays still match this
candidate before stopping Waydroid, restores previous overrides and removes
only this deployment's newly introduced overrides. It then starts the container
service. After rollback, start the graphical session as `noctis`, verify boot,
and restore fallback monitoring per `DEVICE.md`. The rollback helper was saved,
not executed.

Evidence: `logs/unwindstack-la64-20260925/deploy/`, including package/manifest,
installer, final installed hashes/maps, backup, complete test outputs,
`art-installed-final.log`, `installed-art-traces.tar.gz`, `final-logcat.txt`,
`final-state.txt` and `final-waydroid.txt`.

[Implementation and pre-deployment validation](UNWINDSTACK_LOONGARCH64_20260925.md).
