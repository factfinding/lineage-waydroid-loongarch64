# Per-app GPU identity deployment — 2026-09-26

At the user's explicit request, the paired Mesa/Helper/capability update was
installed at approximately 16:19 CST. Waydroid completed boot; the host boot ID
remained `c5164938-ab04-40b3-8368-8cea70f86e84`. This is a local overlay update,
not a rebuilt or published system/vendor image pair. Source remains uncommitted.

## Installed artifacts

| Effective path | SHA-256 |
| --- | --- |
| `/vendor/lib64/libgallium_dri.so` | `34ae0b1352e703974867eaad84f7d2d733cf89ce74d05ea7c7b7b6547e7a9421` |
| `/vendor/lib64/egl/libEGL_mesa.so` | `89df7b39d3783d9b325f30ed212ffe5e30ce75f825b6bebd504c628dac81438a` |
| `/system/build.prop` | `d117191a5e269f2becb078413dcb4e1cb117789a15d3c4662e67ff2551baba48` |

The two libraries are in `/var/lib/waydroid/overlay_rw/vendor/`; build.prop is
in `overlay_rw/system/system/`. Its previous contents were retained exactly,
with only the paired `ro.waydroid.gpu_identity_per_app=1` declaration appended.
The Android system EGL wrapper was not replaced. The matching GLESv2 Mesa
library was already identical to the candidate and needed no replacement.
SurfaceFlinger maps the installed vendor libraries.

Helper's prefix is `/home/noctis/.local/share/waydroid-helper-la64/install`.
Six files changed: launcher shebang, Chinese message catalog, GResource,
`props_page.py`, and the two new `gpu_identity*.py` modules. Other runtime
modules, existing touch behavior, desktop launcher, user settings and layouts
are retained. Only the private prefix was installed, with no system D-Bus or
polkit replacement. The tested source/stage is under
`/home/noctis/helper-gpu-identity-20260926/`; the older remote
`~/waydroid-helper-la64-src` tree was not synchronized by this deployment.

Berberis remains SHA `ac2ef342ab62e16d1f08c43c80613ebcc1f428893a9bb053b4a474d95dfac7dc`.
drirc remains SHA `6376bd518cb270f47c02c4315d21daebe603cbe7b5499e31dd96edc3be2b7402`.
No app data, shader cache, JIT cache or fallback profile was deleted.

## Validation and remaining limits

- Actual mounted hashes and capability readback match; boot completed and
  framework processes remained alive. Normal installed Helper was reopened.
- All 14 installed-driver EGL/GLES controls pass using the system EGL/GLES
  wrappers, **without** a private `LD_LIBRARY_PATH`: defaults, native, both
  presets, custom, child-process inheritance, exact package isolation, long
  package key, invalid value, drirc inheritance/disable/override/restore and
  maximum property length. GL/GLSL versions, extensions, five limits and red
  pixel readback match throughout.
- The installed Helper manager loads 41 real launcher apps and successfully
  saves/reads back Mali, Adreno, custom, native and reset values for a probe-only
  key. All diagnostic keys were restored to their previous empty values.
- The installed full Settings button opens the real app list and the current
  Genshin editor, with a Chinese screenshot. No actual game's selection was
  changed. The device currently has Bilibili Genshin `com.miHoYo.ys.bilibili`,
  whose saved selection is empty. The pre-existing built-in China Genshin
  rule targets `com.miHoYo.Yuanshen`; do not assume it targets the Bilibili
  package. The first installed UI probe assumed the official package and
  failed its lookup; correcting the probe to the observed installed package
  passes, with no product code change.
- Existing full-Helper optional monitor-service and Spinner teardown warnings
  remain. At 16:21:55 Instagram again logged its known setjmp checksum error
  and later SIGILL. Neither issue was fixed in this feature; the crash buffer
  is not empty. No game visual, performance or long-session validation was
  performed in this deployment.

Before restart, actual runtime state had memory=16 and absent ahead/monitor
properties. After restart, the user's previously explicit trial was restored:
`berberis.code_cache_memory_mb=64`, `berberis.code_cache_install_ahead=1`,
`berberis.code_cache_disk_mb=128`, IR/cache/prewarm/region_bundles/fallback_monitor
all 1, and mode `lite-translate-or-interpret`. All values were read back.
These Berberis properties still do not survive a Waydroid restart. The earlier
ahead-install trial's Genshin SIGSEGV remains unexplained; this deployment does
not provide a fix or a new stability conclusion.

## Backups and rollback

Root backup:
`/var/lib/waydroid/deploy-backups/20260926-161802-per-app-gpu-identity/`.
It contains effective old Mesa files/build.prop, the original build.prop
overlay, exact overlay presence information, properties, crash log and 81
pre-restart fallback profiles. `backup-before.tar.gz` SHA-256 is
`c33d0d5fccafcb199790de0048ddd0a044b74b5dc338afb3c1f1e74673b20237`.
The downloaded archive and its effective-file hashes were verified.

Helper backup:
`/home/noctis/.local/state/waydroid-helper-la64/gpu-identity-backup-20260926-161900/`.
It contains prefix/launcher/config backup and before/installed manifests.
`helper-before.tar.gz` SHA-256 is
`727de6eb89848d8c133ad5fdc77c2bdae482bea11b67464ee44beb7e4a3406ec`.
Its archive was checked against the original manifest and downloaded/verified.

For a graphics rollback, stop the noctis Waydroid session and container, then
restore `overlay/system/system/build.prop` from this exact root backup to the
same path under `/var/lib/waydroid/overlay_rw/`. The two new vendor overlay
library paths did not exist before deployment: remove exactly
`overlay_rw/vendor/lib64/libgallium_dri.so` and
`overlay_rw/vendor/lib64/egl/libEGL_mesa.so` while stopped, exposing the old
underlying image files. Verify those effective hashes after restart against
`manifest.json` (Gallium `544370956090…`, EGL `a2b6e339c75f…`). Restore Mesa and
the capability state together; leave drirc and Berberis untouched.

For Helper rollback, exit Helper and restore its `install/` subtree from the
exact archive as noctis; remove only the two added `gpu_identity*.py` modules
if restoring over the current tree. Recompile private GSettings schemas and
reopen Helper. The archive also preserves user config/launcher for recovery,
but do not overwrite later user layout changes unnecessarily. Per-app GPU
properties are independent of Helper; this deployment left all real-app keys
unchanged. Restore the latest user-selected runtime properties after any
Waydroid restart. No cache purge is required.

## Evidence

Local directory `logs/helper-gpu-identity-20260926/deploy/` contains the exact
deployment scripts, manifests, downloaded backups, installed GL runner/results,
real-manager and full-UI logs, screenshot, boot/properties/maps/crash captures.
Earlier candidate build and unit test evidence remains in the parent directory:
19 Mesa tests, 165 Helper tests plus 11 subtests, Meson metadata and GTK checks.
No new fallback-comparison baseline was exported; preserve the dated JIT handoff
and distinguish process identities when comparing later records.
