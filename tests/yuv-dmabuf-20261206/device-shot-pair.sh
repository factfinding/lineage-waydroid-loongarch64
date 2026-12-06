#!/bin/bash
# On the device as root: the same moment of Hongguo's YV12 video seen by
# SurfaceFlinger (screencap) and by KWin (spectacle), and the KWin version.
set -u
P=/var/lib/waydroid/lxc
O=/root/yuv-dmabuf-20261206/run2
a() { timeout 40 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
u() {
    runuser -u noctis -- env XDG_RUNTIME_DIR=/run/user/1000 \
        DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-0 \
        DISPLAY=:0 XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=KDE "$@"
}
kwin_wayland --version 2>/dev/null; dpkg-query -W -f='${Package} ${Version}\n' kwin mesa 2>/dev/null
rm -f /tmp/kwin-pair.png
a screencap -p /data/local/tmp/pair.png &
u timeout 20 spectacle -b -n -f -o /tmp/kwin-pair.png > /dev/null 2>&1
wait
a cat /data/local/tmp/pair.png > $O/pair-android.png
cp /tmp/kwin-pair.png $O/pair-kwin.png
ls -l $O/pair-android.png $O/pair-kwin.png
