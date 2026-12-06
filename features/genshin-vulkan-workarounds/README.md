# Existing Vulkan workaround source

Preserved from the 2026-10-29 investigation, not newly deployed by the 2026-11-09 handoff. Keep the installed identity and copy synchronization layers unchanged. Source and probe results are included; generated shared objects remain outside Git. Historical reports may contain Mac paths: they describe old capture locations, not prerequisites for continuing development. Build against the active AOSP Vulkan headers, LoongArch64 Android toolchain and sysroot; output binaries to the workspace logs directory. See DEVICE.md before any device operation.

Since 2026-12-06 the image's Mesa does both (external/mesa3d `7be85a0`,
`a850e79`): RADV reports the per-app GPU identity, with the Mali-G710 profile
of `identity.c` for `mali-g710` or `custom:ARM|Mali-G710`, and the drirc option
`radv_copy_buffer_barrier` emits the barrier of `copy_sync.c` for
`com.miHoYo.Yuanshen` and `com.miHoYo.ys.bilibili`. The layers are no longer
needed; do not enable them on top. See
[the record](../../tests/vulkan-identity-20261206/README.md).
