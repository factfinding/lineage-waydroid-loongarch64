# Per-app OpenGL identity probe

`probe.c` creates an Android GLES 3 pbuffer, reports process and GL identity,
versions, extensions and five limits, then renders/reads a red pixel. `--as NAME`
re-execs with the selected argv[0] before Mesa's constructors observe it. It is
an independent native LoongArch64 test, not an APK or a game rendering test.

Build against the Android 36 LoongArch64 sysroot, using the project's Clang and
bionic crtbegin/crtend objects, linking `-lEGL -lGLESv2 -lc`. Exact validated
invocation is recorded in the local
`logs/helper-gpu-identity-20260926/probe-build-command.json`.

Stage the built probe and candidate Mesa libraries in a fresh private Android
directory. Use the Mesa ELF SONAMEs as private filenames: `libEGL.so`,
`libGLESv2.so`, `libgallium_dri.so`. Do not replace Android's system EGL wrappers
with those aliases. Run the probe with a private `LD_LIBRARY_PATH` followed by
`/vendor/lib64:/system/lib64`, under a test process name such as
`org.example.gpuprobe`. Configure only its own
`persist.waydroid.gpu_identity.org.example.gpuprobe` property, retaining and
restoring the previous value after testing.

The validated 14-control runner and all raw query outputs are in the same local
log directory (`run-device-probe.py`, `gl-*.log`, `device-probe-results.json`).
It also uses `MESA_DRICONF_EXECUTABLE_OVERRIDE=com.miHoYo.Yuanshen` to test
inheritance of the existing drirc rule while retaining the unrelated test
process's real identity for per-app properties. Real game properties are never
changed. Reuse requires fresh output/staging paths and checking candidate hashes.

Policy tests are part of Mesa's existing `xmlconfig` Meson test target. Helper
tests are in its owning repository (`tests/test_gpu_identity.py` and the two
`tests/manual/gpu_identity*_probe.py` scripts).
