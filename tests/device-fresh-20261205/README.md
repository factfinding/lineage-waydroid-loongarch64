# waydroid-desktop fresh installs on the test host (2026-12-05 to 12-06)

Release validation of waydroid-desktop 0.9.2 and the v0.3.0 image pair on the
real test host: AOSC OS on LoongArch64 with a 4 KiB-page kernel, Plasma
Wayland and an AMD Polaris 10 GPU (radeonsi). The user installed from scratch
three times, starting each time from the desktop package. The existing
installation was moved aside first, and nothing was deleted.

## Scripts

All run on the device as root.

- `fresh-aside.sh`: moves the original installation aside as
  `<path>.before-fresh-SUFFIX` (images, `/var/lib/waydroid`, Android data, the
  desktop's state and the Android launchers) and disables the container
  service. The packages were then removed with `apt-get remove`.
- `fresh-again.sh TAG`: after a test install, moves that install aside as
  `<path>.fresh-TAG` and removes what the desktop and its installer added
  (packages the device did not have, their automatic dependencies, leftover
  configuration and bytecode caches), so the next run starts clean.
- `fresh-restore.sh [SUFFIX]`: moves the test installation aside and the
  original one back, and installs the runtime bundled in the desktop if
  Waydroid is missing.
- `vm-rehearse.sh`: rehearses the three scripts in the AOSC virtual machine
  before they touch the device.

The original installation and runs 1 and 2 are still aside on the device
(`.before-fresh-20261205`, `.fresh-1-20261205`, `.fresh-2-20261205`).

## Run 1 (December 5, 21:08)

surfaceflinger aborted at every boot ("Failed to create a valid texture").
On a host with a render node Waydroid sets `ro.hardware.gralloc=gbm`, and the
image has no such gralloc. The virtual machines render in software and never
took this path. Desktop `712832f` writes `minigbm_gbm_mesa` when a render node
that Waydroid would use exists (not NVIDIA): Android booted in 80 s and
rendered with radeonsi.

## Run 2 (December 5, evening)

- With independent windows enabled and Android not restarted, an application
  opened from the app center started in Android but got no host window, and
  Android paused itself; the hwcomposer reads the setting only at start.
  Desktop `fe82bb0` keeps the pending restart visible and asks on launch.
- Every uninstall from the app center failed (`Failed with code: -3`): the
  image's `waydroid app remove` created a PendingIntent without a mutability
  flag. lineage-sdk `ff40299c` and `15e5ac53` fix it; a preinstalled
  application without an update is refused at once. Verified with an overlay
  jar before the image was rebuilt; desktop `3dd0219` names the refusal.

## Run 3 (December 5, 23:22, to December 6)

The user installed the package from the file manager, imported the downloaded
images, set up Android and installed applications through the browser and an
application store. The run found:

- No sound: new Android data starts with the media volume at 5 of 15. Desktop
  `59482a9` sets `ro.config.media_vol_default=15` on new installs.
- Genshin Impact: Android froze while the game loaded, because new data turns
  the screen off after a minute and Waydroid freezes Android then. The image
  now never turns the screen off (device/waydroid `3f5bfda`), and the game's
  GPU identity and copy barrier, until then Vulkan layers enabled by hand, are
  in the image (external/mesa3d `7be85a0`, `a850e79`; desktop `d5cd9a1`
  manages one identity for GL and Vulkan). See
  [the record](../vulkan-identity-20261206/).
- A short-video application restarted Android when it played software-decoded
  YUV video (hardware/waydroid `b52a7d9`, [record](../yuv-dmabuf-20261206/)).
- Chrome loaded no page: its app zygote aborted every renderer fork
  (Berberis `91d9bd3d`, [record](../chrome-net-20261206/)).

Each rebuilt pair replaced the images over the data of this install, with a
backup in `/var/lib/waydroid/deploy-backups/` and the overlay left empty:

| Time (12-06) | system.img | vendor.img | Backup |
|---|---|---|---|
| 13:04 | `5d1ff2fc` | `fb8faa4a` | `20261206-130414-v0.3.0-identity-images` |
| 18:41 | `6cff4095` | `73f95b6e` | `20261206-184149-v0.3.0-yuv-images` |
| 21:52 | `e96dfa65` | `73f95b6e` | `20261206-215228-v0.3.0-zygote-images` |

With the final pair and desktop `161ed99`, Android booted in 92 s with an
empty crash buffer and the 55 production translator properties, and Chrome
showed pages. In the evening the user played a Genshin Impact domain, then
watched the short-video application while Teamfight Tactics (China) ran next
to it.

Open:

- Android restarted once, on December 6 at 10:46: the hwcomposer's Wayland
  thread aborted while system_server was stalled by an ANR dump of the
  short-video application. The link between the two is not proven, and it was
  not pursued.
- The short-video application sometimes shows a network error, which on retry
  is its own "this version is not safe" verdict. The cause is not known.

The user's screen recordings of run 3 and of the evening session, screenshots
and full logs are not committed.
