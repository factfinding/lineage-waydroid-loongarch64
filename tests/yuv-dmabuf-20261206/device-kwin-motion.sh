#!/bin/bash
# On the device as root, read-only: two KWin screenshots of the playing
# Hongguo episode about 3 s apart (does the host picture advance?), plus the
# YV12 copies the composer made meanwhile. Output directory: $1.
set -u
P=/var/lib/waydroid/lxc
O=/root/yuv-dmabuf-20261206/$1
a() { timeout 40 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
u() {
    runuser -u noctis -- env XDG_RUNTIME_DIR=/run/user/1000 \
        DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-0 \
        DISPLAY=:0 XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=KDE "$@"
}
mkdir -p $O
m=$(a date '+%m-%d %H:%M:%S.000')
for n in 1 2; do
    rm -f /tmp/kwin-motion-$n.png
    u timeout 20 spectacle -b -n -f -o /tmp/kwin-motion-$n.png > /dev/null 2>&1
    cp /tmp/kwin-motion-$n.png $O/kwin-$n.png
    date +%T.%N | cut -c1-12
    sleep 3
done
md5sum $O/kwin-1.png $O/kwin-2.png
echo "copies made: $(a logcat -d -v time -T "$m" | grep -c 'shown as an RGBA copy')"
echo "allocations: $(a logcat -d -v time -T "$m" | grep -c 'GBM-MESA-WRAPPER')"
echo "YV12 buffers: $(a dumpsys SurfaceFlinger 2>/dev/null | grep -c 'req fmt:842094169')"
a dumpsys SurfaceFlinger 2>/dev/null | grep -B1 -A3 'SurfaceView\[com.phoenix' | grep -E 'activeBuffer|buffer|w=720' | head -6 | cut -c1-200
