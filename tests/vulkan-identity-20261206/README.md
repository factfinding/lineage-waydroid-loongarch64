# One GPU identity for GL and Vulkan, and the Genshin copy barrier in RADV (2026-12-06)

Until now `persist.waydroid.gpu_identity.<package>` set only `GL_VENDOR` and
`GL_RENDERER`. The Mali-G710 Vulkan identity and the copy synchronization that
Genshin Impact needs were two Vulkan layers enabled through Android's GPU
debug settings by hand (`features/genshin-vulkan-workarounds/`, 2026-10-29),
and a drirc entry hardcoded `ARM / Mali-G77MC9` (GL only) for
`com.miHoYo.Yuanshen`. Both now live in the image's Mesa (external/mesa3d):

- `7be85a0` radv: report the per-app Waydroid GPU identity. RADV reads the
  same property when it enumerates the physical device. The renderer becomes
  `deviceName`; vendor ARM or Qualcomm (case-insensitive) also sets the vendor
  ID, an integrated device type and the driver ID, name, info and version
  (ARM: the r54p1 Mali-G710 profile of the October layer, device ID
  `0xa8620004` only for `Mali-G710`; Qualcomm: synthetic driver numbers, the
  raw `driverVersion` is `0x802fa000` = 512.762.0 in Qualcomm's numbering,
  which `VK_API_VERSION_MAJOR` in the probe prints as 0). Other vendors keep
  RADV's IDs. New preset `mali-g710` for both APIs. The hardcoded radeonsi
  entry is removed: the control center sets the identity per app.
- `a850e79` radv: barrier after buffer copies for Genshin Impact. The drirc
  option `radv_copy_buffer_barrier` emits the layer's whole-buffer barrier
  (transfer write -> all commands, memory read/write) at the end of
  `radv_CmdCopyBuffer2`. It is enabled for `com.miHoYo.Yuanshen` and
  `com.miHoYo.ys.bilibili` in a radv section of `00-mesa-defaults.conf`:
  Android reads drirc as XML at run time and installs only that file, as
  `/vendor/etc/drirc`. `00-radv-defaults.conf` is not on the device, so
  entries there have no effect on Android.

waydroid-desktop `d5cd9a1` adds the Mali-G710 preset and says on the settings
page that OpenGL ES and Vulkan report the same identity.

## Host tests

`xmlconfig_test` in the September host build
(`logs/helper-gpu-identity-20260926/mesa-host`, run with the absolute
`HOME`/`DRIRC_CONFIGDIR` of `src/util/tests`): 19 tests pass, including the
new `mali-g710` preset. Desktop: 127 Python and 13 Node tests pass.

## Device tests

Libraries built in `out-release` (`m libgallium_dri vulkan.radeon`):
`libgallium_dri.so` `6e462299…`, `vulkan.radeon.so` `aea74427…`, and `drirc`
(`00-mesa-defaults.conf` of `a850e79`) `283bd1e5…`. They were put into the
empty vendor overlay of the device (`/var/lib/waydroid/overlay/vendor/`,
README in `deploy-backups/20261206-122104-mesa-identity/`) and Android was
restarted as noctis (boot 56 s): `deploy.log`.

- `identity-probe.c` (`build-identity-probe.sh`) queries the properties
  through the core, 2 and 2KHR entry points (and the Vulkan 1.2 driver
  fields), hashes the capability fields, creates a device and runs 64
  host-checked `vkCmdCopyBuffer` rounds of 9216 bytes at an offset. Mesa
  names the process by the basename of `argv[0]`, so `device-identity-test.sh`
  runs hard links named like packages. The September GL probe
  (`logs/helper-gpu-identity-20260926/candidate/probe`, `--as NAME`) checks
  GL.
- `probes.log`: every preset, `custom:ARM|Mali-G710` (same as `mali-g710`),
  a custom unknown vendor (only the name changes), an invalid value and
  another package (native), and a `:worker` child (the package's identity).
  Limits, features, memory, queue, cache/device/driver UUID hashes, API and
  conformance versions are the same in every case, and every copy passes.
  The Mesa log has one identity line per probe with a setting, and the
  barrier line only for the two Genshin process names. GL with `mali-g710`
  and `custom:ARM|Mali-G710` reports `ARM / Mali-G710`. The
  `amdgpu.ids` message on stderr is libdrm's and predates this change.
- `genshin.log` (`genshin-logs.sh`): Genshin Impact (Bilibili), started with
  `waydroid app launch` as noctis, with its property `custom:ARM|Mali-G710`
  set in the control center and no GPU debug layer settings. The process maps
  the overlay `vulkan.radeon.so`, logs the barrier and the Mali-G710 identity,
  and renders with Vulkan (`Vulkan AdjustPrimarySwapChain`); the crash buffer
  is empty.

The fresh data of this install had the default screen timeout of one minute,
and Android froze while the game loaded. device/waydroid/waydroid `3f5bfda`
makes the longest timeout the default of new data; on this device it was set
by hand (`settings put system screen_off_timeout 2147483647`).

Rollback of the overlay test: stop the session as noctis, remove
`lib64/libgallium_dri.so`, `lib64/hw/vulkan.radeon.so` and `etc/drirc` from
`/var/lib/waydroid/overlay/vendor/`, and start the session.

## The rebuilt pair on the device

The pair was rebuilt incrementally with these commits and device/waydroid/waydroid `3f5bfda`: system.img `5d1ff2fc`
(system incremental `1796531551`) and vendor.img `fb8faa4a`, whose Mesa files
are byte-identical to the overlay files above. At 13:04 `device-swap-identity.sh`
installed the pair on the device (user-approved), moved the overlay files into
the backup `deploy-backups/20261206-130414-v0.3.0-identity-images/` and
installed waydroid-desktop `62e243e`. In `swap.log`, Android booted in 68 s
with the image's Mesa files. The probes report Mali-G710, the barrier is on
for the Genshin process name, the copy test passes, and the crash buffer is
empty.
