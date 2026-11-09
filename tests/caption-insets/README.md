# Caption geometry probe

`build-probe.sh OUTPUT` builds a target-35 debug APK for checking window content:

- `metrics=false` fills the parent and is the accepted content-fit control.
- `metrics=true` sizes content from `Display.getMetrics`, a separate diagnostic for applications
  using metric-based layouts. Its mismatch is not evidence of Bili's width-based player bug.
- `transparent=true` requests a transparent caption and handles its insets explicitly; use with
  `metrics=false`.

The top yellow and bottom green strips must both be visible. Clicking the green strip logs
`CaptionProbe: CLICK ... bottom=true`. `GEOMETRY` records measured content/container, legacy metrics,
window metrics, caption height and density. This probes geometry and input, not game performance.

Example Android command, after installation:

```sh
am start -W -f 0x10008000 -n org.waydroid.captionprobe/.MainActivity --ez metrics false
```

Then, from the development host:

```sh
scripts/fit-waydroid-content.py --package org.waydroid.captionprobe --apply
```

Use `build-geometry.sh OUTPUT` after building framework headers for a root-side fixture. Supply the
running zygote's BOOTCLASSPATH and Android runtime root environment when invoking `app_process`.
The fixture's `density TASK_ID DPI` and `resize TASK_ID LEFT TOP RIGHT BOTTOM` operations reject
all packages except this probe. `info TASK_ID` only reads task configuration and compatibility.
Changing only this task's density exercises real 54- and 72-pixel captions without changing global
DPI. Restore the original task density when finished.

Repeat the fit at each density and verify that content height equals `ceil(width * 9 / 16)`, both
strips remain visible/clickable, and a second dry run reports unchanged bounds (no accumulated
caption padding). The tool intentionally leaves subsequent user resizing unrestricted.

See `docs/SEAMLESS_CAPTION_METRICS_20261024.md` for recorded device tests and the rejected SystemUI
experiment. No caption-metrics SystemUI patch or per-app compatibility property is deployed.
Remove only the test APK and its own uploaded fixtures after testing; retain application data and
all deployment backups.
