# v0.3.0 source and image snapshot

This source tag corresponds to the December 6, 2026 LineageOS 23.2 / Android 16
Waydroid image pair for LoongArch64 (system build incremental `1796531551`).

- All 33 Android forks and Chromium carry the coordinated `v0.3.0` tag.
  `frameworks/waydroid`, `hardware/waydroid`, `lineage-sdk` and
  `system/sepolicy` are new forks in this release, and `external/perfetto` and
  `packages/apps/SetupWizard` are new patch queues.
- `projects.tsv` records each Android source commit, base and tree. Patch-mode
  projects are published as author-preserving patch queues; applying them can
  produce different commit IDs but must reproduce the recorded source tree.
- `components.tsv` pins the WebView, the host packages and waydroid-desktop
  0.9.2, the control center that installs this image pair.
- Installed LLVM/Rust binaries remain generated inputs. The Rust artifact row
  records its source checkout before toolchain installation, not the generated
  toolchain contents. Bootstrap sources and recipes are retained under
  toolchains/.
- The images were built with `scripts/build-images.sh` in a new, empty build
  directory (`OUT_DIR=out-release`) on December 3, then rebuilt incrementally
  in the same directory for seven fixes found by the installer tests and four
  changes from the test on the real device. The
  pinned manifest differs from the clean build only in these projects:
  - `hardware/waydroid` and `device/waydroid/waydroid`: a health HAL reports a
    host without a battery as a full battery on AC power (the setup wizard had
    warned about a low battery at 42%).
  - `device/waydroid/waydroid`: no swipe keyguard. After the setup wizard,
    Android booted to a swipe keyguard, and applications opened from the host
    were paused at once and showed no window. A PIN, pattern or password still
    locks.
  - `frameworks/base`: when the host resumes a suspended Android, the
    inactivity timeout starts again, so Android is not suspended again before
    the window of the application that resumed it appears.
  - `packages/apps/SetupWizard`: once setup has finished without it, the
    LineageOS setup wizard leaves home to the launcher and does not disable
    the status bar. waydroid-desktop 0.9.2 skips Google's setup wizard on new
    installs (`ro.setupwizard.mode=DISABLED`); the LineageOS wizard then
    started as home and either left the status bar disabled or showed its own
    welcome page.
  - `frameworks/base`: time that Waydroid keeps Android frozen no longer
    counts toward the Watchdog or the service, broadcast and application
    start timeouts. Uptime keeps running while the container is frozen:
    after a long pause the Watchdog restarted system_server, and the other
    timeouts raised ANR dialogs. The Watchdog discounts a wait that ends
    more than a check interval late; the other timeouts count only the time
    Android ran.
  - `frameworks/base`: while `persist.waydroid.host_timezone` is set,
    Android's time zone follows it at boot and within a minute of a change.
    Google's setup wizard sets America/Los_Angeles a few minutes after the
    first boot, whether it is walked or skipped. waydroid-desktop 0.9.2
    sets the property to the host's zone on new installs and can turn this
    off.
  - `lineage-sdk`: `waydroid app remove`, which waydroid-desktop uses to
    uninstall applications, failed for every package, because Android 16
    rejects a PendingIntent that does not state its mutability. Android
    cannot uninstall a preinstalled application that has no update; that
    is now reported at once instead of only in Android's log.
  - `external/mesa3d`: one GPU identity per application for OpenGL ES and
    Vulkan. RADV reports `persist.waydroid.gpu_identity.<package>` as the
    Vulkan device, with the vendor and driver IDs of ARM or Qualcomm, and a
    Mali-G710 preset is added; the GL identity hardcoded for Genshin Impact
    (China) is removed. RADV also puts a barrier after buffer copies for both
    Genshin Impact packages, whose skinning read just-copied bone matrices
    without one. Both had been Vulkan layers enabled by hand.
  - `device/waydroid/waydroid`: new Android data never turns the screen off on
    its own. Waydroid freezes Android when its screen turns off, after a
    minute without input by default, which froze games and videos.
  - `hardware/waydroid`: video that a software decoder writes in a YUV format
    (YV12, NV12) reaches the host as RGBA copies that Android's GPU driver
    renders. The composer had submitted only the first plane of such a
    buffer, which KWin rejected as a fatal error, so Android restarted when
    a short-video application played such an episode. With every plane,
    KWin 6.7 draws three-plane YV12 in red.
  - `frameworks/libs/binary_translation`: Chrome loads pages again. Its
    application zygote preloads Chrome's ARM64 library through Berberis and
    forks every renderer, and each fork aborted: a background gear-up
    thread failed ART's single-threaded check, and a mapped AOT artifact
    of a guest system library kept descriptors that the zygote does not
    allow. A zygote now starts no translator threads and maps no AOT
    artifacts; its children use both as before.
  The toolchain and the standalone WebView were not rebuilt; the WebView
  source is unchanged since v0.2.3.
- The image sets the 55 production `berberis.*` properties, so the translator
  runs with the tested switches without a host configuration. The translator
  is the code deployed on the test host as library `83cbb22d` on December 1
  with the zygote change above. Its device suite passed 4508 tests with the
  production switches, with and without that change; with all switches off,
  the December 1 code failed one known test of the disabled call inlining.
- On the test host the December 3 clean pair replaced the September 26 images
  with the data kept and the overlay moved aside. Android booted in 120 s with
  an empty overlay, the 55 properties and an empty crash buffer, the AOT
  manager reconciled 1539 sources, and an ARM64 application started cold
  through Berberis. See [the record](../../tests/v030-images-20261203/README.md).
- waydroid-desktop 0.9.2 installed the pair before the uninstall fix (the
  final system image adds only the lineage-sdk change) on a clean Debian virtual
  machine (Plasma Wayland). The setup wizard was skipped and Android booted
  in 339 s to the launcher in the session's language. After 300 s paused,
  an application opened in its window, system_server kept running and no
  ANR was raised. Android returned to the host's time zone within a minute
  after Google's setup wizard had changed it. On the AOSC OS virtual machine
  installed on December 3 (Plasma X11, nested Weston), the same pair replaced
  the earlier one over its existing data:
  Android booted in 255 s with no keyguard, and after 300 s paused an
  application opened in its window with system_server still running. See
  [the installer tests](../../tests/installer-vm-20261201/README.md).
- On the test host (AOSC OS, Plasma Wayland, an AMD Polaris 10 GPU) the user
  installed waydroid-desktop 0.9.2 and the pair from scratch three times, with
  the earlier installation moved aside. The runs found the gralloc choice on a
  GPU host, which the desktop now sets, the uninstall failure and the four
  changes from the real device; each rebuilt pair then replaced the images
  over the data of the third install. With the final pair Android booted in
  92 s with an empty crash buffer, Chrome showed pages, and Genshin Impact, a
  short-video application and Teamfight Tactics (China) ran. See
  [the record](../../tests/device-fresh-20261205/README.md).
- The image contains Google services and Play Store, whose proprietary sources
  are not part of this source publication. Upstream component licenses apply.

[Download images and installation instructions](https://github.com/factfinding/waydroid-loongarch64-builds/releases/tag/v0.3.0-lineage-23.2).
Use a 4 KiB-page host kernel. ARM64 compatibility remains experimental and the
test host's earlier automatic resets remain unexplained.
