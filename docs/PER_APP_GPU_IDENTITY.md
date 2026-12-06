# Per-application OpenGL GPU identity — 2026-09-26

Status: **deployed to the local LA64 device on 2026-09-26 at 16:19 CST**.
Mesa, the paired capability marker and the private Helper installation were
updated together. Waydroid restarted and completed boot; the host did not reboot.
No application data, shader/JIT cache, key layout or existing profile was cleared.
This is an overlay/Helper deployment, not a new full-image release.
See the [deployment verification and rollback](PER_APP_GPU_IDENTITY_DEPLOY_20260926.md).

Helper now offers Instance Details → Settings → Application GPU Identity →
Manage Applications, alongside the [per-app touch controls](PER_APP_TOUCH_COMPAT.md).
Each application has a searchable entry and an editor with default rules, real
GPU information, Mali-G77MC9, Adreno 750, or a custom vendor/renderer pair.
Save checks property readback; reset restores existing compatibility rules.
Completely reopen the target app after changing its selection.

## Android/Mesa contract

`persist.waydroid.gpu_identity.<package>` contains one complete selection:

| Value | Effect |
| --- | --- |
| Empty/unset | Retain all normal drirc rules |
| `native` | Clear `force_gl_vendor` and `force_gl_renderer` only |
| `mali-g77` | `ARM` / `Mali-G77MC9` |
| `adreno-750` | `Qualcomm` / `Adreno (TM) 750` |
| `custom:<vendor>\|<renderer>` | Custom nonempty printable ASCII names, 91 bytes maximum for the complete value |
| Invalid/unknown | Retain normal drirc rules; Helper displays an unrecognized setting and allows explicit reset |

Properties persist across Waydroid restarts. Package keys are independent;
there is no shared app-list value limit. Mesa reads one atomic property at
screen initialization, after drirc, and updates the two string options together.
It uses the actual process name rather than `MESA_DRICONF_EXECUTABLE_OVERRIDE`.
Android `package:service` processes inherit the package's selection; prefix
matches and native executable paths are rejected. Missing driver options or
allocation failure preserve the original pair.

> 2026-12-06: the China Genshin rule below was removed, and RADV reports the
> same per-app identity to Vulkan, with a new `mali-g710` preset
> ([record](../tests/vulkan-identity-20261206/README.md)).

The existing [China Genshin rule](GENSHIN_GPU_PROFILE.md) is retained verbatim.
Default therefore retains ARM/Mali for that process; selecting real GPU
explicitly clears those two overrides. Other driver compatibility options are
preserved in either case. GL/GLSL versions, extensions, limits and the physical
GPU are unchanged. Vulkan identity is outside this implementation.

The product declares `ro.waydroid.gpu_identity_per_app=1` only when Mesa is
selected (`TARGET_USE_MESA != false`). Helper checks that capability before
loading or writing settings, so old images cannot report an ineffective save.
Deploy this marker only together with the matching Mesa implementation.

## Source and validation

Mesa source:

- `external/mesa3d/src/util/waydroid_gpu_identity.h`: key/selection validation.
- `external/mesa3d/src/util/xmlconfig.{c,h}`: apply the pair after drirc and read
  the Android property during screen initialization.
- `external/mesa3d/src/util/tests/xmlconfig.cpp`: policy, limits, precedence,
  invalid values, exact scope and unmodified unrelated options.
- `device/waydroid/waydroid/device.mk`: paired capability declaration.

Helper source: `waydroid_helper/gpu_identity.py`, `gpu_identity_dialog.py`,
Settings button/template, Meson install list and Chinese translations. The
existing touch implementation and its settings are retained.

Validation completed:

- Android `m -j8 libgallium_dri libEGL_mesa libGLESv1_CM_mesa libGLESv2_mesa`.
  The target `system/build.prop` also builds and contains the capability marker.
- All 19 host Mesa XML configuration tests, including four new tests.
- All 165 Helper Python tests and 11 subtests; 32 cases are new. Meson build,
  desktop/schema/AppStream checks, focused real GTK interaction tests and the
  staged full Helper Settings entry pass. Existing Spinner teardown and absent
  optional monitor-service warnings remain outside this feature.
- Fourteen native LoongArch64 Android EGL/GLES controls with privately staged
  Mesa libraries: default, real GPU, both presets, custom strings, Android
  subprocess inheritance, prefix isolation, a 192-character package name,
  invalid value, inherited/disabled/overridden/restored Genshin drirc rule,
  and the maximum 91-byte property value.
- All controls retain identical GL/GLSL versions, extension lists and five
  queried limits. Each renders and reads a red pixel successfully. The probes
  restore their own properties in a `finally` block and never change real game
  selections. These checks are not game performance or universal compatibility
  claims.
- The real unprivileged Waydroid CLI saves and reads back preset, custom,
  native and reset values for a probe-only key, then restores it. Helper
  correctly rejects the live old image's missing capability marker.

Probe source and reproduction: [`tests/gpu-identity`](../tests/gpu-identity/README.md).
Local evidence: `logs/helper-gpu-identity-20260926/`, including
`before/`, `candidate-hashes.json`, `candidate/`, `build-mesa.log`,
`mesa-host-tests-final.log`, `helper-tests-device.log`, `helper-meson.log`,
`gtk-final.log`, `waydroid-cli-roundtrip.log`, `device-probe-results.json`
and `gpu-settings.png`. The preview uses a fake app list and performs no saves.

Private probe libraries:

| File | SHA-256 |
| --- | --- |
| `libgallium_dri.so` | `34ae0b1352e703974867eaad84f7d2d733cf89ce74d05ea7c7b7b6547e7a9421` |
| `libEGL.so` (built as `libEGL_mesa.so`) | `89df7b39d3783d9b325f30ed212ffe5e30ce75f825b6bebd504c628dac81438a` |
| `libGLESv2.so` (built as `libGLESv2_mesa.so`) | `7333b70018a87b2c5466aca03c22abc27ed26f0a27bce76fe259397f4a672b05` |

## Deployment scope

The local coordinated Helper/Mesa/capability update is installed; published
images still need the matching implementation. Follow the workspace `DEVICE.md`:
back up effective Mesa files, matching overlays and build.prop before replacing
anything; back up the user's Helper prefix separately. Preserve the current
Berberis/APEX overlays, drirc rules, app data, profiles, user layouts and cache
settings. A container restart for a consistent graphics/capability update must
be scheduled around running games; afterward restore the latest authorized
nonpersistent JIT/cache/monitor settings and verify the actual mounted files.
The September 26 user-selected 64 MiB/ahead trial must not silently be replaced
with source defaults; see the current handoff for its status and limitations.

Rollback must restore the matching Mesa files and capability state together,
then restart Waydroid. A Helper-only rollback may leave per-app properties on
disk; empty values restore driver defaults. No shader-cache purge is required
by this feature. Complete images have not been rebuilt for it, and no source
commit or GitHub publication has been performed.
