# Touch compatibility probes

`TouchCompatProbe.java` exercises the installed framework's policy by reflection:
explicit on/off, legacy defaults and Android SIMPLE_GLOB behaviour, 100 packages,
and a real property key longer than 91 bytes. It restores its one test property's
previous value in a finally block and does not change the legacy list. Build it
with the workspace JDK (`javac --release 11`), dex it with Android SDK `d8`, push
the jar to `/data/local/tmp/touch-probe.jar`, and run from a live Android shell:

```sh
CLASSPATH=/data/local/tmp/touch-probe.jar app_process -Xhidden-api-policy:disabled /system/bin TouchCompatProbe
```

Run as a shell with permission to write Waydroid properties (or as root). A successful run prints
`PASS 214 checks; property key length=217`. Check actual output, not just the
process exit status. Keep the Waydroid window visible so its container does not
freeze during the run.

`app/` contains a separate native-ART activity that logs delivered MotionEvent
sources. Package: `org.waydroid.touchcompatprobe`. Build with Android SDK
`javac`, `d8`, `aapt2`, `zipalign` and `apksigner`. The app needs no permissions.
For each flag value, force-stop and relaunch its activity, then inject:

```sh
input mouse swipe 180 240 380 240 200
```

Expected down/move/up sources are `0x2002` with the per-app override `0`, and
`0x1002` with `1`. An explicit `input touchscreen swipe` must stay `0x1002`
even when the override is `0`. Read logs tagged `TouchCompatProbe` for only the
current app PID. Restore the test property and remove the probe app afterward.
