# Vulkan hardware and ARM64 bridge probes

The same `probe.c` runs as a native LA64 executable, ARM64 executable through
`berberis_program_runner_arm64`, and a JNI library in separate LA64/ARM64 APKs.
It requires the tested AMD discrete GPU, computes 4096 exact uint32 values in
eight rounds, exercises instance/device function pointers and a properties
pNext chain, and frees resources. APK mode additionally creates an Android
surface and swapchain and presents 60 GPU-cleared frames.

`compute.comp` is compiled with the existing NDK `glslc`. `build-probe.py` uses
the project Clang/Android sysroot for LA64 and the Android NDK for ARM64.
`build-apk.py` uses the existing SDK/JDK and generates a test-only signing key;
the key is not needed outside local test rebuilding and is not distributed.
The dated script paths refer to the local development workspace; create fresh
private log, staging, and backup directories before reusing them.

Predeployment isolation: `isolated.c` creates a private mount namespace before
binding a complete copied hw directory containing the candidate. `mount-test.c`
is for the test APK's already separate namespace only. The launcher checks
that its namespace differs from init, zygote, SurfaceFlinger, and system_server
before mounting; never run it in a production or shared namespace. The APK waits
for its private `files/go` marker before loading the library. `app-test.py`
records namespace identity, PASS logs, mapped libraries and `files/result`.

`installed-tests.py` runs each executable three times against installed drivers.
`app-test-installed.py` repeats both APK tests without mount overrides.
`final-check.py` verifies original package/UID set, configuration and overlay
hashes, security state, translator and HWC identity, and removes only this task's
private staging directory after tests. The APKs are uninstalled separately.

No validation layers, full Vulkan conformance suite, complex graphics pipeline,
frame-rate improvement, or sustained game stability is claimed. Swapchain tests
exercise clear/present; the compute pipeline supplies shader compilation and
exact GPU result verification. Test failure paths report errors but may rely on
process teardown to reclaim partial resources; this is not a production client.
