# Per-application touch compatibility (2026-09-19)

Waydroid Helper now exposes **Instance Details → Settings → Application Touch
Compatibility → Manage Applications**. The searchable list shows app labels and
package names with a switch for mouse-as-touch. Saves are verified by property
readback. Fully exit and reopen the affected app to apply a changed setting.
An undo button restores its legacy default.

## Framework contract

`ViewRootImpl` resolves the setting when creating a window through
`WaydroidAppCompat.isMouseAsTouchEnabled(packageName)`:

1. `persist.waydroid.fake_touch.<exact package name>=1` enables conversion.
2. The same property set to `0` disables it, even if the legacy list matches.
3. Missing, empty or invalid values use the original
   `persist.waydroid.fake_touch` wildcard-list behaviour.

Each app has an independent one-byte value, removing the shared 91-byte package
list bottleneck. The legacy list is preserved rather than migrated or widened.
The settings remain device-wide, matching the original Waydroid policy. This
uses the existing down/move/up source conversion, not a new multi-touch or key
mapping implementation.

The image advertises `ro.waydroid.fake_touch_per_app=1`. Helper checks this
capability and session state before displaying switches or saving; older images
show an update message and retain the legacy editor. Helper uses the normal
`waydroid` CLI with serialized, bounded commands; it does not require ADB or a
new privileged service for this page. The existing CLI can report failure with
exit status zero, so write readback is mandatory.

## Validation

- `m -j8 framework-minus-apex` completes successfully, including API checks.
- Helper passes 133 Python tests plus 11 subtests, including 100 independently
  configured apps, precedence, restore-default, malformed packages, long keys,
  old-image rejection and failed writes. Meson build and three metadata checks
  pass.
- Real GTK tests pass for switch handling, undo, failed-save recovery, search
  and unsupported-image UI. The complete installed Helper's Settings button
  opens the page, reads 41 launchable apps (including the temporary probe), and
  saves/restores a real setting. Fruit Ninja was toggled off and on through the
  installed UI and is left explicitly enabled. The temporary probe APK was
  removed after validation.
- The installed framework passes 214 policy/property checks, including a real
  217-byte property key. See `tests/touch-compat/TouchCompatProbe.java`.
- A native-ART test activity receives all down/move/up events as source `0x2002`
  with the override disabled (13 mouse events), and `0x1002` with it enabled
  (14 mouse events). Real touchscreen-source injection remains `0x1002` with
  the override disabled (13 events). The test override is restored afterward.
- Android reaches `sys.boot_completed=1`. Host boot ID is unchanged. The
  previously deployed Xiaohongshu JNI bridge library is unchanged.

Existing warnings from Helper's optional monitor service and Spinner teardown
appear in the full-window probe; they do not prevent the new page's checks.
Private evidence and screenshots are under `logs/helper-touch-20260919/`.

## Deployment and rollback

Only Helper's user install, `system/framework/framework.jar` and the capability
line in `system/build.prop` were updated. Full system/vendor images were not
rebuilt or replaced. This feature is not included in the published v0.2.3 image.
App data, legacy touch rules, keyboard layouts and JIT settings were preserved.

Final framework SHA-256:
`39fa5c78812cb04c0363620873565e4e43ef41d182a4538b1b09e7fa6ac12a48`.
Effective system/build.prop SHA-256:
`b8a888dd2000e686eaf6175698f95bf716df62714ad2569497685e844bbc90e4`.

Android backup:
`/var/lib/waydroid/deploy-backups/20260919-180701-per-app-touch/`.
It contains the original effective files, saved overlays or overlay-absent
markers, and the initial candidate framework. To roll back, stop the container,
restore the saved overlays (or remove only these two overrides when their
original-overlay markers are absent), and restart the container and desktop
user's session. Restore both the framework and capability property together.
Keep the existing Berberis overlay and all application data.

Helper backup:
`~/.local/state/waydroid-helper-la64/touch-backup-20260919-180750/`.
`install-prefix.tar.gz` preserves the prior user install. Restore it to the same
private prefix with Helper closed; remove only the newly introduced
`touch_compat.py` and `touch_compat_dialog.py` if returning fully to the old
installation. The old framework ignores per-app properties and still reads the
unchanged legacy list.
