# Android 16 seamless windows

This patch queue connects LineageOS 23.2's WindowManager and SurfaceFlinger
front end to the existing Waydroid multi-window HWC. It targets the project
revisions in `base-revisions.json`; apply after checking out the integration
manifest and its fork revisions:

```bash
./scripts/apply-seamless-patches.sh /path/to/lineage-waydroid-23.2
```

The script checks every patch before applying changes and accepts an already
applied queue. Existing unrelated modifications are not part of these patches.
The owning Android projects must be committed separately if publishing fork
updates; this queue does not update their remote branches automatically.

## Data path

WindowManager names application task/window surfaces
`TID:<task-id>#<package>/<name>`. Android 16's SurfaceFlinger snapshot builder
inherits this identity down the structural hierarchy, including BLAST buffers,
SurfaceView buffers and task decorations. Relative-Z links do not change
ownership. Reparenting, including hidden subtrees, updates the identity; system
windows reset it and IME windows use the HWC's `InputMethod` identity.

This is a separate composition field: descendants retain their original debug
names and metadata collection need not be enabled. CompositionEngine sends the
inherited identity through Waydroid's existing `setLayerName` extension after
setting the HWC Z index. The existing HWC groups layers by task ID into Wayland
toplevel windows and handles host input/focus/close events.

Task windows use the union of their submitted layer frames as their host geometry.
Their subsurfaces are positioned relative to that union, while input retains the
original Android display coordinates. The shared virtual display is not resized
by task-window configure events. In seamless mode it reserves enough space for
the connected host output, so one application can cover that output without
changing the other applications' display. Remove any legacy `wm size` override
when deploying this path: Android's logical and physical display sizes must agree.
Keep the old value with the rollback record.

`vendor.waydroid.window@1.3` adds `beginMove(taskId)`. The Shell caption handlers
use it for mouse drags in seamless mode. The HWC checks that the active pointer
grab belongs to the requested task, releases Android's button state, and passes
the original Wayland button serial to `xdg_toplevel.move`. Caption buttons defer
the transfer until drag slop is exceeded so ordinary menu/minimize/maximize/close
clicks still work. Full UI, touchscreen gestures, and unavailable services retain
Android handling.
Deploy the new vendor interface library, matching vendor manifest/product
compatibility matrix, HWC and SystemUI together.

`vendor.waydroid.window@1.4` adds native edge/corner resize, maximize/fullscreen
requests, task minimum-size hints and a one-way configure callback into Shell.
The HWC keeps the original pointer-grab serial for `xdg_toplevel.resize`, retains
the normal window size for restoration, and acknowledges a configure only when
the matching Android geometry is ready. Obsolete configure serials are coalesced.
Window creation waits for its first configure on a private event queue, using
proxy wrappers and draining pending events before returning to the normal queue.
This avoids holding the window mutex while waiting for its normal dispatch thread.
The first task background commit waits for task geometry and child buffers.
The task's Android canvas position is independent of its host desktop position.

Shell applies the requested dimensions through a window-change transition so both
the app and its caption relayout, including Android 16 tasks whose decorations
exist before they enter an organized Desk. These resize transitions present the
final dimensions without a scaling animation and retain only the newest pending
configure per task. The native window state drives maximize/restore behavior.
Fullscreen uses the compositor's fullscreen state; the Android caption remains
available for restoring the window. Hidden Android system bars do not intercept
fullscreen input; full UI and keyguard retain normal system-bar handling. Freeform tasks in seamless mode do not become
invisible merely because a sibling covers the shared Android canvas.

Both the standalone and Lineage SDK host launch services request Android freeform mode when seamless mode is
enabled, so independently launched tasks remain visible together. Both package
launches and host intent launches use these options. Launches made through the
Android launcher continue to use normal Android policy. Non-resizable apps are
still subject to Android's existing compatibility behavior.

Shell-owned decoration containers carry their own task identity: a newly created
Task can acquire its base intent after its surface has already been created.
The Android desktop wallpaper activity is excluded from host application windows.

For tagged buffers in multi-window mode, compositor corners, blur, shadows and
borders are disabled. These effects would force buffers into a shared GPU client
target that the current HWC cannot split by task. This trades those cosmetic
effects for independently visible application buffers; disabling multi-window
mode and restarting restores ordinary effect handling.

The HWC clipboard receiver also uses a single asynchronous pipe reader. It never
roundtrips or performs a blocking read from a Wayland selection callback, which
blocked inside nested selection callbacks during the device trial. A self-offer
also needs the dispatch loop to remain runnable. New selections cancel stale
transfers; reads are bounded to two seconds and one MiB and publish only at EOF.

The host keyboard-focus callback copies the task ID under the window mutex and
releases that mutex before calling Android. Otherwise WindowManager can wait
for a presentation that HWC cannot perform while the callback holds its lock.

The native task service also needs Android 16 Binder transaction offsets:
`setFocusedTask=20`, `removeTask=22`, `removeAllVisibleRecentTasks=23` relative to
`FIRST_CALL_TRANSACTION`. The inserted `setTaskIsPerceptible` call occupies 21.

## Validation and limits

See [`tests/seamless`](../../tests/seamless/README.md) for the animated Canvas/
SurfaceView probe, snapshot unit tests, generated-AIDL comparison and KWin
inspection helper. A separate test harness fix passes the newly required
`canAllocateHwcDisplayIdForVDS` argument in `TestableSurfaceFlinger`.

Task geometry, mouse caption movement, edge/corner resize, maximize, fullscreen,
restore and compositor tiling are integrated with the host compositor.
This does not add per-task virtual displays or independent DPI.
See the [host resize/fullscreen deployment](../../docs/SEAMLESS_HOST_RESIZE_20261010.md)
for final artifacts, runtime evidence, Android test blockers and rollback.
See the [earlier deployment evidence](../../docs/SEAMLESS_HOST_GEOMETRY_20261008.md)
for the initial geometry and movement implementation. Fullscreen-only apps, protected video,
games, orientation changes, popups and IMEs require application-specific testing.

## 2026-10-18 software-rendering follow-up

[`follow-ups/20261018-shm-pixels.patch`](follow-ups/20261018-shm-pixels.patch)
applies on top of the October 10 hardware/waydroid queue. It is separate from
the deployed October 10 artifact manifest and is not applied automatically by
`apply-seamless-patches.sh`:

```bash
git -C hardware/waydroid apply --check /path/to/20261018-shm-pixels.patch
git -C hardware/waydroid apply /path/to/20261018-shm-pixels.patch
m -j8 hwcomposer.waydroid waydroid_shm_pixels_test
out/host/linux-x86/nativetest64/waydroid_shm_pixels_test/waydroid_shm_pixels_test
```

The private headless Sway/WayVNC display used by the `waydroid-desktop` tab
prototype exposed a software-path failure: RGB565 SurfaceView buffers passed an
invalid unsigned SHM format to Wayland, disconnecting HWC and restarting Android's
framework. The follow-up converts supported CPU buffers to mandatory ARGB8888,
honors source pixel stride and RGB565's two-byte pixels, checks allocation sizes,
and rejects unsupported formats before issuing protocol requests. EGL readback
uses the same BGRA byte order. The four host tests pass, including all 65,536
RGB565 values, padding, channel/alpha handling and rejected sizes/formats.

The new module built successfully and was installed **only in the Debian loong64
test VM**, over its October 10 Seamless overlays. Its SHA-256 is
`716b3f3640fb901a3d5759df5e6de4e8ed98c530a1f32e79ab39dbef4ff8c4d0`.
Real Canvas and RGB565 SurfaceView frames and keyboard/pointer input were tested
through the Electron canvas. This is not a full-image build or a physical AOSC
device deployment. The physical-device artifact manifest remains unchanged.

VM backups are retained at `/var/lib/waydroid/deploy-backups/20261018-tabs-seamless`
and `/var/lib/waydroid/deploy-backups/20261018-tabs-shm`. Stop Android/LXC before
restoring `hwcomposer.waydroid.so.before` from the latter to
`/var/lib/waydroid/overlay_rw/vendor/lib64/hw/hwcomposer.waydroid.so`.
The former includes the VM-only overlay rollback script and original state.
Local build, protocol-error and runtime evidence is under
`logs/waydroid-desktop-tabs-20261018/`; the desktop repository records its own UI
integration test and packaging limits.

The subsequent
[`20261018-viewport-crop.patch`](follow-ups/20261018-viewport-crop.patch)
applies after the SHM patch. Restoring several tasks exposed a separate
`wp_viewport: source rectangle out of buffer bounds` disconnect. The original
crop code expanded every fractional extent to at least one pixel, which can
exceed a small buffer, and did not bound the far edge. The follow-up clamps
against transformed buffer dimensions and quantizes edges together into
Wayland's 24.8 fixed coordinates. Empty/nonfinite/unrepresentable crops detach
the affected layer until a valid frame arrives. Three host tests cover fractional
one-pixel crops, edge rounding, clipping and rejected values. This does not
establish correctness of all rotated or protected-video content.

The combined VM candidate SHA-256 is
`729478008aafbf032940811d7ac2e46c3866db943d85d0357cbbecfd22b9cba4`.
Its predecessor is retained in
`/var/lib/waydroid/deploy-backups/20261018-tabs-viewport/hwcomposer.waydroid.so.before`.
Both follow-up patches reverse and reapply in order to reproduce their exact
source changes; the existing October source work is preserved separately.

A third follow-up,
[`20261018-default-gralloc-metadata.patch`](follow-ups/20261018-default-gralloc-metadata.patch),
applies after the viewport patch. Native GDB caught the later Calculator crash
in `CopyShmPixels`: a real 921×54 caption allocation (200,704 bytes) was described
by stale layer-index sideband metadata as 921×576. Reading that extent caused
SIGSEGV before Android's recursive signal handler reported SIGABRT. Default
software gralloc now takes dimensions, format and stride from the validated
allocator handle associated with the actual buffer. The copy also checks its
read span against the allocation size before accessing pixels. Other gralloc
backends retain their existing metadata paths. The handle ABI comes from this
product's `hardware/libhardware/modules/gralloc/gralloc_priv.h`.

The combined module builds successfully; five SHM tests and three viewport tests
pass. The new allocation regression uses the observed caption dimensions and
checks that rejected copies leave destination memory untouched. All three
follow-up patches reverse and reapply in order to reproduce the exact ten files.
The VM-only candidate SHA-256 is
`e419d1f2e0fac39aebf20c5a11fad1652b7a6fec42795adc3dd6137cf3777eb6`;
its predecessor is backed up at
`/var/lib/waydroid/deploy-backups/20261018-tabs-metadata/hwcomposer.waydroid.so.before`.
GDB evidence is retained in `hwc-gdb.txt` and `hwc-gdb-handle.txt` under the dated
local evidence directory. Runtime validation of this candidate is recorded by
`waydroid-desktop/docs/VALIDATION.md`. Both the ordinary Calculator/Files tab
workflow and the two-task Canvas/RGB565 input workflow passed continuously on
this candidate; system_server/SurfaceFlinger stayed at PIDs 455/255 and the crash
buffer was empty. Setup is incomplete in this VM, so Launcher HOME and Settings
home assertions were explicitly excluded. The private probe was uninstalled.
This is bounded prototype validation, not evidence about all applications.

A separate earlier system_server pre-watchdog and recursive signal-handler abort
during stack dumping remains unresolved. This VM candidate is not a stable
release or a validated physical-device deployment. Keep the original device
artifacts/backups and the `server-restart-all.txt` failure evidence.
