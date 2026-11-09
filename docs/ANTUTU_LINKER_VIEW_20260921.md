# Antutu startup: ARM64 linker file and maps view

## Failure and evidence

Antutu `com.antutu.ABenchMark` 12.0.1(OB-1), version code 120000102, crashed at
startup on the LoongArch64 Android 16 Waydroid device with:

```text
java.lang.UnsatisfiedLinkError: No implementation found for int com.bun.miitmdid.t.b()
(tried Java_com_bun_miitmdid_t_b and Java_com_bun_miitmdid_t_b__)
```

The failure occurs in the OAID SDK's `MdidSdkHelper` initialization, before the
benchmark itself starts. `libmsaoaidsec.so` loads successfully. Bounded uprobes
show its outer `JNI_OnLoad` running, calling into unpacked code, and returning
`JNI_VERSION_1_4`. No `RegisterNatives` call was observed. This alone does not
indicate a registration bug: the unpacked module contains the static JNI export
`Java_com_bun_miitmdid_t_b__`, while the outer module does not.

The NagaLinker v8.92-l loader locates Android linker internals to publish the
unpacked symbol table. Its ARM64 function at offset `0x1c308` searches maps for
standard linker names; the file read at `0x1d58c` opens `/system/bin/linker64`.
The actual guest linker is `/system/bin/arm64/linker64`. Previously, the maps
search instead found the native APEX linker, and the standard file path also
opened the native LoongArch linker. The SDK could not update the guest library's
linker symbol metadata, so the later JNI symbol lookup failed.

## Controlled experiment

The installed JIT and all optimization settings were kept unchanged. An
app-process-only debugger experiment renamed the guest linker in the emulated
maps descriptor and redirected the standard linker file read to the ARM64 file.
Antutu then reached `com.android.module.app.ui.home.activity.MainActivity` and
remained alive after detachment. The screenshot shows the home page. Renaming
the maps entry alone did not produce a surviving main activity.

The debugger briefly stopped on an ART SIGBUS before detaching; the application
continued afterward. This stop is not evidence of a new application crash.
No APK, app data, or guest instruction bytes were modified.

## Fix

For ARM64 guest calls only:

- Show the actual `/system/bin/arm64/linker64` mapping under the conventional
  `/system/bin/linker64` name, retaining its address, offset and permissions.
- Redirect read-only opens of that exact conventional path to the ARM64 file.
- Preserve native APEX linker paths and native host opens. Reject aliasing for
  write/create/truncate/append, `O_NOFOLLOW`, `O_DIRECTORY`, and `O_PATH` requests.

This fixes the file/maps mismatch without application-specific symbol scanning
or a JNI-address fallback. JIT decoding, IR, LBT and register caches are unchanged.
The alias is limited to these read interfaces; it is not general filesystem
virtualization of every linker path, stat, or readlink operation.

Source changes are in the Berberis project:

- `kernel_api/open_emulation.cc`
- `kernel_api/include/berberis/kernel_api/arm64_linker_view.h`
- `runtime/arm64/guest_linker_view_test.cc`
- `runtime/arm64/Android.bp` (test source registration)

## Validation and deployment

- Library and test module build: passed with `m -j8`.
- New device tests: 4/4 passed, including real ELF machine/inode checks and a
  real mapping read through the guest `/proc/self/maps` interface.
- Complete device correctness suite: 286/286 passed.
- Full product build: `m -j8 systemimage vendorimage` passed. EROFS decoding
  and the vendor filesystem check passed; the embedded Berberis hash matches
  the installed candidate. The image pair was not deployed.
- Three consecutive normal cold starts reached MainActivity (Android PIDs
  4369, 4833, 5226), with no Antutu fatal exception, native fatal signal or
  missing-native-method error in the captured logs. The last process remained
  alive through an additional 60-second observation. Exit history shows the
  explicit force stops used for testing, with no new Antutu crash entry.
- The first post-restart check at 15 seconds after launch was too early: the
  app was still on its startup screen. It subsequently reached MainActivity.
  The final verifier waits for the activity instead of assuming a fixed delay.
- The app maps the installed candidate inode/hash, `TracerPid=0`; no diagnostic
  probes remain. Android reports `sys.boot_completed=1`; JIT and integer IR
  remain enabled, and the host boot ID is unchanged.
- Full benchmark execution was not tested. At completion the user had switched
  to installing the separate Antutu 3D package; that installation was left alone.

A separate background Instagram process (PID 4125, UID 10140) started from its
boot receiver and logged `setjmp checksum mismatch` at 21:07:16, followed by a
startup ANR and process death. This is not an Antutu crash. Its relationship to
this change has **not** been tested; do not claim a globally empty crash buffer
or a complete cross-application regression pass. Evidence is preserved in
`verification-final/logcat-1.txt` and `events-after-deploy.txt`.

Installed library SHA-256:
`23f59ef0d30b8bdb7c6c3e06d7ddd7ef66402e8639cb2c84eb7bc8a16fdb9fc8`.
Previous library SHA-256:
`83f57f2e657651280132c10a0a3f69e13ea16e3fbb0b7d65f26d6baf69d0fe99`.
Backup:
`/var/lib/waydroid/deploy-backups/20260921-antutu-linker-view/libberberis_arm64.so`.

Only the Berberis overlay library was replaced, with a Waydroid session/container
restart. Application data and installed image files were preserved. Rollback
uses the exact backup above and the normal stop/install/start procedure in
`DEVICE.md`.

Private diagnostic/build/test artifacts are in `logs/antutu-20260921/` in the
workspace and `/home/noctis/antutu-20260921/` on the device. Proprietary APKs and
memory dumps remain untracked diagnostics and must not be included in the public
source repository.
