#!/bin/bash
# On the device as root, with the RGBA copy composer ff89d44b: open the
# Hongguo series from the home feed (wait up to 120 s), then measure the
# composer's CPU time over 20 s of playback and compare SurfaceFlinger's and
# KWin's screenshots of the same moment. Run directory: $1.
set -u
P=/var/lib/waydroid/lxc
O=/root/yuv-dmabuf-20261206/$1
a() { timeout 40 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
u() {
    runuser -u noctis -- env XDG_RUNTIME_DIR=/run/user/1000 \
        DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-0 \
        DISPLAY=:0 XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=KDE "$@"
}
top() { a dumpsys activity activities 2>/dev/null | grep -m1 topResumedActivity | grep -o '[a-zA-Z.]*/[a-zA-Z.]*' || true; }
cpu() { awk '{print $14 + $15}' /proc/$1/stat; }
mkdir -p $O
[ "$(lxc-info -P $P -n waydroid -sH)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1
hwc_host=$(pgrep -x composer@2.1-se | head -1)
mark=$(a date '+%m-%d %H:%M:%S.000')
case "$(top)" in
    *ShortSeriesActivity) echo "series already open" ;;
    *)
        a input tap 900 885
        for i in $(seq 12); do
            sleep 10
            t=$(top)
            echo "t=$((i * 10)) s: top $t"
            case "$t" in *ShortSeriesActivity) break ;; esac
        done ;;
esac
sleep 15
c0=$(cpu $hwc_host); sleep 20; c1=$(cpu $hwc_host)
echo "composer CPU over 20 s: $(( (c1 - c0) * 100 / (20 * $(getconf CLK_TCK)) ))% of one core"
rm -f /tmp/kwin-check.png
a screencap -p /data/local/tmp/check.png &
u timeout 20 spectacle -b -n -f -o /tmp/kwin-check.png > /dev/null 2>&1
wait
a cat /data/local/tmp/check.png > $O/android.png
cp /tmp/kwin-check.png $O/kwin.png || true
a logcat -d -v time -T "$mark" > $O/main.txt || true
a logcat -d -b crash -v time -T "$mark" > $O/crash.txt || true
echo "== composer lines"
grep -E 'wayland-hwc|E/hwcomposer|create_dmabuf_wl_buffer|create_converted_yuv_buffer|egl_convert_yuv|YUV conversion' $O/main.txt | cut -c1-200 | head -12
echo "copies: $(grep -c 'shown as an RGBA copy' $O/main.txt)"
echo "== buffer formats"
a dumpsys SurfaceFlinger 2>/dev/null | grep -o 'w/h:[0-9x]*, usage: 0x[0-9a-f]*, req fmt:[0-9]*' | sort | uniq -c
echo "== crash buffer"
cut -c1-200 $O/crash.txt | head -10
echo "== KWin errors"
journalctl --since "-4min" --no-pager -o short-precise | grep -E 'kwin.*(error|client communication)' | cut -c1-200 | head
echo "composer pid: $(a pidof android.hardware.graphics.composer@2.1-service) (host $hwc_host)"
