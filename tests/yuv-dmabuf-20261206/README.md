# YUV video through KWin: the Hongguo composer crash and red frames (2026-12-06)

红果免费短剧 (`com.phoenix.read`) plays some episodes through a software
decoder (ByteVC2) that writes HAL YV12 buffers by CPU: 720x1282, usage
`0x933`, `req fmt:842094169`. Other episodes are RGBA. At 13:57 opening a
series killed Android's display: KWin logged `importing the supplied dmabufs
failed`, disconnected the composer, `hwc_wayland_thread` aborted and Android
restarted. The "网络出错" banner on the home feed is the app's generic error
and is not related (the videos play).

## Cause

- The gralloc is `minigbm_gbm_mesa`. It allocates YV12 as three planes with
  minigbm's private fourcc `'9997'` (`DRM_FORMAT_YVU420_ANDROID`, the same
  layout as `DRM_FORMAT_YVU420`), and `YCbCr_420_888` as two-plane NV12, both
  with an invalid modifier (linear).
- `create_dmabuf_wl_buffer` submitted only plane 0, with that fourcc. A
  failed `create_immed` is a fatal protocol error.
- `waydroid_dmabuf_import_probe` (`device-dmabuf-probe.sh`, `probe-kwin.log`)
  imports gralloc buffers with the asynchronous `create`. For YV12 and NV12
  at 720x1280, 1920x1080 and 854x480, one plane with the gralloc fourcc
  fails and all planes with the host fourcc are created. RGBA works either
  way.

## Fix 1: every plane, host fourcc (composer `11b350af`, 14:28)

- `create_dmabuf_wl_buffer` takes every plane of the cros handle and the
  host fourcc (`DmabufFormat.h`), and skips a format KWin does not advertise.
- `device-hwc-yuv.sh` (`deploy-hongguo.log`) and `device-hongguo-series.sh`
  (`series-back.log`): no crash; KWin imports the YV12 buffers with three
  planes; the composer pid stays the same.
- But KWin 6.7.6 draws three-plane YV12 as its luma only, in red
  (`device-shot-pair.sh`, `device-kwin-shot.sh`, `kwin-shot.log`). The DRM
  state (`device-plane-state.sh`, `plane-state.log`) shows only the AR30
  primary plane and the cursor plane in use, so this is KWin's GL import, not
  a scanout plane.

## Fix 2: an RGBA copy rendered by Android's EGL (composer `ff89d44b`, 14:49)

- Unless `persist.waydroid.convert_yuv=false`, a YUV buffer reaches KWin as an
  RGBA gralloc copy. The composer's EGL worker samples the YUV buffer through
  `samplerExternalOES` and renders the copy. A buffer that was shown in the
  previous `hwc_set` is not rendered again: it stayed its layer's current
  buffer, so its producer could not write it.
- `device-hwc-yuv-copy.sh` (`deploy-copy.log`), `device-series-check.sh`
  (`series-check-run5.log`) and `device-next-episode.sh`
  (`next-episode-run6.log`): a YV12 episode shows the right colors in KWin;
  the composer used 6% of one core.
- `device-alloc-rate.sh`: 1568 gralloc allocations in 20 s of playback (about
  78 per second). The copy belonged to the buffer object, and `buffer_map` is
  cleared at every geometry change, which SurfaceFlinger reports for most
  frames of a video.

## Fix 3: copies kept by the YUV buffer (composer `5683e3c9`, 15:03)

- Copies are kept in `display::yuv_copies` by the YUV buffer's dma-buf inode
  and freed after 120 `hwc_set` calls without use. Committed as
  `hardware/waydroid` `b52a7d9` (all three fixes, with the host test
  `waydroid_dmabuf_format_test` and the device probe).
- `device-hwc-yuv-cache.sh` (`deploy-cache.log`) and `device-cache-check.sh`
  (`cache-check-run8.log`), episode 4 in YV12:
  - 2 gralloc allocations in 20 s of playback;
  - the composer at 1% of one core;
  - the right colors in KWin, and the picture advances;
  - the composer pid unchanged, no KWin errors, an empty crash buffer.

## Overlay deploys

The three composers went into the vendor overlay
(`/var/lib/waydroid/overlay/vendor/lib64/hw/hwcomposer.waydroid.so`). Backups:

- `deploy-backups/20261206-142809-hwc-yuv-planes`: the overlay was empty;
- `deploy-backups/20261206-144912-hwc-yuv-copy`: `11b350af`;
- `deploy-backups/20261206-150313-hwc-yuv-cache`: `ff89d44b`.

## Rebuilt image pair (18:41)

The user asked to rebuild the pair and then to install it on the device with
the overlay removed ("重编镜像对吧", "编完直接在设备上换新镜像对、移除 overlay").

- `logs/release-v0.3.0/rebuild-yuv.sh` rebuilt the pair incrementally in
  `out-release` (18:28 to 18:30): system.img `6cff4095` (zst `d13e15e7`,
  993240752 bytes), vendor.img `73f95b6e` (zst `fa2d931a`, 64373612 bytes).
  The incrementals are unchanged (system 1796531551, vendor 1796298495).
- vendor.img's composer is the device-tested `5683e3c9`. system.img differs
  from `5d1ff2fc` only in file times. `device-compare-system.sh`
  (`compare-system.log`) mounted both images: 6437 files with the same
  content, modes, owners, sizes, links and xattrs. The 269 entries with new
  times are directories plus `etc/NOTICE.xml.gz` (same bytes) and
  `etc/linker.config.pb`, which the build rewrote.
- waydroid-desktop `691c2cb` pairs the pair. Its 0.9.2 debs are AOSC
  `8c4cb228` and Debian `b6420fc9`.
- `device-swap-yuv.sh` (`swap.log`) installed the pair from
  `~/下载/waydroid-v0.3.0` with the AOSC deb, and moved the overlay composer
  into `deploy-backups/20261206-184149-v0.3.0-yuv-images`. That backup also
  holds the December 6 pair and the three config files.
  - Android booted in 53 s and the overlay is empty.
  - The container's composer is `5683e3c9`, and `screen_off_timeout` is
    still 2147483647.
  - The crash buffer was empty.
- Hongguo now opens in a small portrait window, so the tap of
  `device-hongguo-open.sh` (`image-check-run9.log`) missed the series and
  the swipes reached the series page. `device-step.sh keyevent 4` returned to
  the player.
- `device-cache-check.sh run10` (`image-check-run10.log`), YV12 playback:
  - no gralloc allocations in 20 s;
  - the composer at 1% of one core;
  - the right colors in KWin;
  - the composer pid unchanged, no KWin errors.
- `device-kwin-motion.sh` (`kwin-motion-run11.log`): two KWin screenshots 4 s
  apart show different shots of the episode.
- Rollback: stop the session as noctis and `waydroid-container`, then copy
  `images/system.img` and `images/vendor.img` from the backup back to
  `/etc/waydroid-extra/images/`.

## Not fixed here

- Processes in the crash buffer aborted with `mmap failed: Out of memory`
  (14:53, 14:54, 18:46, 18:49).
- Hongguo shows the toast "当前版本不安全，请到正规应用市场下载".

The screenshots (`run*/`) and full logcats stay on the dev box: they hold app
video frames and device identifiers.
