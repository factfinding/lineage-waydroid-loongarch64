# SELinux auto integration test

Run `device-tests.py` as host root only on the authorized LoongArch Waydroid test machine described by `~/aosp-la64/DEVICE.md`. It assumes Android is running with SELinux already Disabled. It never changes the security mode, and refuses a different initial mode.

Prerequisites: current `libberberis_arm64.so`, `berberis_aot`, `berberis_aot_worker`, `berberis_program_runner_arm64` (renamed `runner`) and `smoke` in Android `/data/local/tmp/selinux-auto-20261024/candidate/`. The host-visible data root must match the script. The frozen validated candidates are in `~/aosp-la64/logs/selinux-auto-20261024/final-artifacts.tar.gz`; their manifest contains hashes. `smoke.S` is the minimal ARM64 syscall/call-return fixture and can be assembled with the AOSP AArch64 clang/LLD using `--target=aarch64-linux-android -nostdlib -static -fuse-ld=lld -Wl,-e,_start`.

The script creates only task-private files and one hidden fixture directory under `/data/app`, launches private brokers, tests JIT/AOT, uses a child mount namespace to mask `/proc/filesystems`, and creates a separate temporary noexec tmpfs store. Its finally block stops brokers, unmounts that private tmpfs and deletes the fixture. Logs/candidates/ordinary private stores remain for inspection. Archive old test results and remove only these task-private stores before rerunning. Never remove original app data, caches, images or backups.

Capture and restore the pre-test Waydroid session state separately. Check the original package/UID inventory, config and installed-library hashes, nonpersistent properties, test mounts and SELinux mode after the test. The dated report documents the exact completed cleanup for this run.

Unit coverage is `berberis_runtime_arm64_loongarch64_tests --gtest_filter=AotSelinuxTest.* --gtest_repeat=2 --gtest_shuffle`. Four-mode classification is injected only through local read-only test callbacks; there is no runtime mode override. Enforcing runtime policy/domain-transition validation requires a separate appropriately configured test environment and is not claimed by these Disabled-host tests.
