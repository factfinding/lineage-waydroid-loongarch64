#!/bin/bash
# On the device as root, read-only: which buffers the display hardware scans
# out now (DRM atomic state: planes, framebuffer formats), the formats of
# SurfaceFlinger's visible layers, and a KWin screenshot of the same moment.
set -u
P=/var/lib/waydroid/lxc
O=/root/yuv-dmabuf-20261206/run3
mkdir -p $O
a() { timeout 40 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
u() {
    runuser -u noctis -- env XDG_RUNTIME_DIR=/run/user/1000 \
        DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-0 \
        DISPLAY=:0 XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=KDE "$@"
}
mountpoint -q /sys/kernel/debug || mount -t debugfs none /sys/kernel/debug 2>/dev/null
for s in /sys/kernel/debug/dri/*/state; do
    echo "== $s"
    awk '/^plane\[/ {p=$0} /crtc=|fb=|format=|size=|crtc-pos=/ {print p " | " $0}' "$s" | grep -v 'crtc=(null)' | head -40
done
echo "== SurfaceFlinger layers with a buffer"
a dumpsys SurfaceFlinger 2>/dev/null | grep -E 'activeBuffer|format=|SurfaceView|com\.phoenix\.read' | grep -E 'SurfaceView|format' | cut -c1-200 | head -20
echo "== top: $(a dumpsys activity activities 2>/dev/null | grep -m1 topResumedActivity | grep -o '[a-zA-Z.]*/[a-zA-Z.]*')"
rm -f /tmp/kwin-run3.png
u timeout 20 spectacle -b -n -f -o /tmp/kwin-run3.png > /dev/null 2>&1
cp /tmp/kwin-run3.png $O/kwin.png 2>/dev/null && echo "KWin screenshot saved"
