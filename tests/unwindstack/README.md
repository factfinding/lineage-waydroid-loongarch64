# LoongArch64 unwind integration probes

Read the workspace `DEVICE.md` before operating the local device. These probes
use a temporary mount namespace, not the active framework's libraries.

1. Build the device and host x86_64 `libunwindstack_unit_test` targets, the system
   and ART APEX `libunwindstack.so`, runtime and bootstrap `linker64`, and
   `crash_dump64`. Use envsetup/lunch and at most `-j8`. Avoid the aggregate host
   x86 test target until the existing i686 Rust sysroot mismatch is resolved.
2. Stage the device test directory and its offline data, system library as
   `libunwindstack.so`, ART library as `libunwindstack-art.so`, rebuilt ART `libart.so`, runtime linker as
   `linker64`, and these probe files in
   `/data/local/tmp/unwindstack-la64-20260925/`.
3. Compile `UnwindSigquitProbe.java` against Android's SDK jar and convert with
   `d8` to `sigquit-probe.jar`. Stage the jar in the same directory.
4. Run the native suite with `LD_LIBRARY_PATH` set to the staged directory and
   `-j2`. The staged test executable is `tests/libunwindstack_unit_test`.
   On the host, run `prepare-offline-links.py` on the staged `tests/offline_files`
   directory through `/proc/CONTAINER_PID/root`. This honors the upstream
   `links.txt` fixture manifests; no expected unwind results are changed.
5. As host root, run:

   ```sh
   python3 /proc/CONTAINER_PID/root/data/local/tmp/unwindstack-la64-20260925/isolated-run.py \
       CONTAINER_PID /system/bin/app_process /system/bin UnwindSigquitProbe
   ```

   The wrapper copies the container mount namespace, makes its mounts private,
   binds the four staged files, enters the container PID namespace, sets
   `no_new_privs` to exercise debuggerd's fallback path, and executes only the
   probe. Core file generation is disabled for the probe. The actual Android
   mounts are untouched. Require three `ALIVE` lines, `PASS`, exit 0, and three
   successful tombstoned writes. Preserve the matching `/data/anr/trace_*` files
   and verify that they contain Java and native stack frames.
6. In the same private namespace, a shell that sends itself SIGABRT validates
   the fallback reporter. Require the intended signal termination, a tombstone
   with ABI `loongarch64`, plausible PC/SP/registers and symbolized frames, and
   no `recursed signal handler call`. Do not send the signal to a live app or
   system_server. Check live hashes and framework PIDs after the probes.

The unit tests are part of the existing `libunwindstack_unit_test` presubmit
entry in `system/unwinding/libunwindstack/TEST_MAPPING`. These integration probes
remain separate because they require the local device's namespace layout.
