#!/bin/bash
# On the device as root, in the Hongguo series player with composer 5683e3c9
# (cached RGBA copies): swipe to the next episode (up to 5 times) until
# SurfaceFlinger holds YV12 buffers (req fmt 842094169) and the picture
# changes, then count gralloc allocations and the composer's CPU time over
# 20 s and compare SurfaceFlinger's and KWin's screenshots. Run directory: $1.
set -u
P=/var/lib/waydroid/lxc
O=/root/yuv-dmabuf-20261206/$1
a() { timeout 40 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
u() {
    runuser -u noctis -- env XDG_RUNTIME_DIR=/run/user/1000 \
        DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-0 \
        DISPLAY=:0 XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=KDE "$@"
}
yv12() { a dumpsys SurfaceFlinger 2>/dev/null | grep -c 'req fmt:842094169' || true; }
moving() {
    local x y
    x=$(a screencap 2>/dev/null | md5sum); sleep 1; y=$(a screencap 2>/dev/null | md5sum)
    [ "$x" != "$y" ] && echo yes || echo no
}
cpu() { awk '{print $14 + $15}' /proc/$1/stat; }
mkdir -p $O
[ "$(lxc-info -P $P -n waydroid -sH)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1
echo "top: $(a dumpsys activity activities 2>/dev/null | grep -m1 topResumedActivity | grep -o '[a-zA-Z.]*/[a-zA-Z.]*')"
hwc_host=$(pgrep -x composer@2.1-se | head -1)
mark=$(a date '+%m-%d %H:%M:%S.000')
for i in 1 2 3 4 5 6; do
    n=$(yv12); mv=$(moving)
    echo "swipe $((i - 1)): YV12 buffers $n, picture changing: $mv"
    [ "$n" -gt 0 ] && [ "$mv" = yes ] && break
    [ "$i" = 6 ] && break
    a input swipe 960 800 960 250 300
    sleep 15
done
sleep 5
m=$(a date '+%m-%d %H:%M:%S.000')
c0=$(cpu $hwc_host); sleep 20; c1=$(cpu $hwc_host)
echo "window from $m: composer CPU $(( (c1 - c0) * 100 / (20 * $(getconf CLK_TCK)) ))% of one core"
a logcat -d -v time -T "$m" > $O/window.txt || true
echo "gralloc allocations in the window: $(grep -c 'GBM-MESA-WRAPPER' $O/window.txt || true)"
echo "YV12 buffers now: $(yv12), picture changing: $(moving)"
rm -f /tmp/kwin-check.png
a screencap -p /data/local/tmp/check.png &
u timeout 20 spectacle -b -n -f -o /tmp/kwin-check.png > /dev/null 2>&1
wait
a cat /data/local/tmp/check.png > $O/android.png
cp /tmp/kwin-check.png $O/kwin.png || true
a logcat -d -v time -T "$mark" > $O/main.txt || true
a logcat -d -b crash -v time -T "$mark" > $O/crash.txt || true
echo "== composer lines"
grep -E 'I/hwcomposer|E/hwcomposer|wayland-hwc' $O/main.txt | cut -c1-200 | head -16
echo "== buffer formats"
a dumpsys SurfaceFlinger 2>/dev/null | grep -o 'w/h:[0-9x]*, usage: 0x[0-9a-f]*, req fmt:[0-9]*' | sort | uniq -c
echo "== crash buffer"
cut -c1-200 $O/crash.txt | head -10
echo "== KWin errors"
journalctl --since "-3min" --no-pager -o short-precise | grep -E 'kwin.*(error|client communication)' | cut -c1-200 | head
echo "composer pid: $(a pidof android.hardware.graphics.composer@2.1-service) (host $hwc_host)"
