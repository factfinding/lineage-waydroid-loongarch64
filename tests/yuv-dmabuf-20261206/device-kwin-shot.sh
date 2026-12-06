#!/bin/bash
# On the device as root, while Hongguo plays a series with the YUV plane
# composer: take a host screenshot through KWin (what KWin renders from the
# YV12 subsurface), and count KWin's and the composer's open fds and
# dma-bufs 20 s apart (wl_buffers recreated every frame would grow them).
set -u
P=/var/lib/waydroid/lxc
O=/root/yuv-dmabuf-20261206/run2
a() { timeout 40 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
u() {
    runuser -u noctis -- env XDG_RUNTIME_DIR=/run/user/1000 \
        DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-0 \
        DISPLAY=:0 XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=KDE "$@"
}
kwin=$(pidof kwin_wayland | cut -d' ' -f1)
hwc=$(a pidof android.hardware.graphics.composer@2.1-service)
hwc_host=$(pgrep -x composer@2.1-se | head -1)
count() {
    local pid=$1
    echo "fds $(ls /proc/$pid/fd | wc -l) dmabufs $(ls -l /proc/$pid/fd 2>/dev/null | grep -c 'dmabuf') rss_kB $(awk '/VmRSS/ {print $2}' /proc/$pid/status)"
}
echo "top: $(a dumpsys activity activities 2>/dev/null | grep -m1 topResumedActivity | grep -o '[a-zA-Z.]*/[a-zA-Z.]*')"
echo "t=0  kwin $(count $kwin) | composer($hwc/$hwc_host) $(count $hwc_host)"
sleep 20
echo "t=20 kwin $(count $kwin) | composer $(count $hwc_host)"
rm -f /tmp/kwin-yuv-shot.png
u timeout 20 spectacle -b -n -f -o /tmp/kwin-yuv-shot.png > /dev/null 2>&1
if [ -s /tmp/kwin-yuv-shot.png ]; then cp /tmp/kwin-yuv-shot.png $O/kwin-shot.png; echo "host screenshot saved"; else echo "no host screenshot"; fi
echo "composer pid now: $(a pidof android.hardware.graphics.composer@2.1-service)"
