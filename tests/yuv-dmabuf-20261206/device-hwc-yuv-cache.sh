#!/bin/bash
# On the device as root (user request 2026-12-06: "修好就部署到设备上吧"):
# replace the overlay composer ff89d44b (an RGBA copy per YUV buffer object,
# remade at every geometry change: about 78 gralloc allocations per second
# while a YV12 episode played) with 5683e3c9, which keeps the copies by the
# YUV buffer's dma-buf inode and frees them after about 120 hwc_set calls
# without use. Restart Android as noctis, open a Hongguo series, swipe until
# an episode is YV12, then count gralloc allocations over 20 s, measure the
# composer's CPU time and compare SurfaceFlinger's and KWin's screenshots.
# Rollback: stop the session as noctis, copy hwcomposer.waydroid.so from the
# printed backup back to overlay/vendor/lib64/hw/, start.
set -eu
W=/var/lib/waydroid
P=$W/lxc
D=/root/yuv-dmabuf-20261206
O=$D/run7
HWC=5683e3c9b6ffd67a5dbb287f8e8c6735073d71a362e77979a55261e437115358
G=com.phoenix.read
OVL=$W/overlay/vendor/lib64/hw/hwcomposer.waydroid.so
a() { timeout 40 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
u() {
    runuser -u noctis -- env XDG_RUNTIME_DIR=/run/user/1000 \
        DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-0 \
        DISPLAY=:0 XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=KDE "$@"
}
state() { lxc-info -P $P -n waydroid -sH 2>/dev/null || echo STOPPED; }
top() { a dumpsys activity activities 2>/dev/null | grep -m1 topResumedActivity | grep -o '[a-zA-Z.]*/[a-zA-Z.]*' || true; }
yv12() { a dumpsys SurfaceFlinger 2>/dev/null | grep -c 'req fmt:842094169' || true; }
cpu() { awk '{print $14 + $15}' /proc/$1/stat; }
[ "$(sha256sum $D/hwcomposer-cache.so | cut -c1-64)" = $HWC ] || { echo "hash mismatch" >&2; exit 1; }
mkdir -p $O

echo "== stop Android ($(state))"
[ "$(state)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1 || true
u waydroid session stop || true
for _ in $(seq 60); do
    s=$(state); [ "$s" != RUNNING ] && [ "$s" != FROZEN ] && break; sleep 1
done
echo "state: $(state)"
bk=$W/deploy-backups/$(date +%Y%m%d-%H%M%S)-hwc-yuv-cache
mkdir -p "$bk"
cp -a $OVL "$bk/"
echo "Overlay composer before the cached YUV RGBA copies: ff89d44b (one copy per buffer object). Rollback: copy hwcomposer.waydroid.so back to overlay/vendor/lib64/hw/." > "$bk/README"
install -m 644 $D/hwcomposer-cache.so $OVL
echo "backup: $bk"
sha256sum "$bk/hwcomposer.waydroid.so" $OVL

echo "== start Android as noctis"
u setsid -f waydroid session start > /root/hwc-yuv-cache-session.log 2>&1 < /dev/null
for i in $(seq 300); do
    [ "$(state)" = RUNNING ] && [ "$(a getprop sys.boot_completed 2>/dev/null)" = 1 ] && break
    sleep 1
done
echo "boot_completed after ${i} s"
a sha256sum /vendor/lib64/hw/hwcomposer.waydroid.so
sleep 10
hwc=$(a pidof android.hardware.graphics.composer@2.1-service)
hwc_host=$(pgrep -x composer@2.1-se | head -1)
echo "composer pid: $hwc (host $hwc_host)"

echo "== Hongguo: home feed, then a series"
mark=$(a date '+%m-%d %H:%M:%S.000')
u timeout 60 waydroid app launch $G
for i in $(seq 9); do
    sleep 10
    t=$(top)
    echo "t=$((i * 10)) s: composer $(a pidof android.hardware.graphics.composer@2.1-service) top $t"
    case "$t" in *SplashActivity) break ;; esac
done
sleep 20
a input tap 900 885
for i in $(seq 6); do
    sleep 10
    t=$(top)
    echo "series t=$((i * 10)) s: composer $(a pidof android.hardware.graphics.composer@2.1-service) top $t"
    case "$t" in *ShortSeriesActivity) break ;; esac
done
sleep 10
for i in 1 2 3 4 5 6; do
    n=$(yv12)
    echo "swipe $((i - 1)): YV12 buffers $n"
    [ "$n" -gt 0 ] && break
    a input swipe 960 800 960 250 300
    sleep 15
done

echo "== 20 s of playback"
m=$(a date '+%m-%d %H:%M:%S.000')
c0=$(cpu $hwc_host); sleep 20; c1=$(cpu $hwc_host)
echo "composer CPU over 20 s: $(( (c1 - c0) * 100 / (20 * $(getconf CLK_TCK)) ))% of one core"
echo "gralloc allocations over 20 s: $(a logcat -d -v time -T "$m" | grep -c 'GBM-MESA-WRAPPER' || true)"
rm -f /tmp/kwin-run7.png
a screencap -p /data/local/tmp/run7.png &
u timeout 20 spectacle -b -n -f -o /tmp/kwin-run7.png > /dev/null 2>&1
wait
a cat /data/local/tmp/run7.png > $O/android.png
cp /tmp/kwin-run7.png $O/kwin.png || true

a logcat -d -v time -T "$mark" > $O/main.txt || true
a logcat -d -b crash -v time -T "$mark" > $O/crash.txt || true
echo "== composer lines"
grep -E 'wayland-hwc|E/hwcomposer|create_dmabuf_wl_buffer|create_converted_yuv_buffer|make_yuv_copy|egl_convert_yuv|YUV conversion' $O/main.txt | cut -c1-200 | head -24
echo "copy log lines: $(grep -c 'shown as an RGBA copy' $O/main.txt || true)"
echo "gralloc allocations since launch: $(grep -c 'GBM-MESA-WRAPPER' $O/main.txt || true)"
echo "== SurfaceView buffer formats"
a dumpsys SurfaceFlinger 2>/dev/null | grep -o 'w/h:[0-9x]*, usage: 0x[0-9a-f]*, req fmt:[0-9]*' | sort | uniq -c
echo "== crash buffer"
cut -c1-200 $O/crash.txt | head -10
echo "== KWin errors"
journalctl --since "-6min" --no-pager -o short-precise | grep -E 'kwin.*(error|client communication)' | cut -c1-200 | head
echo "top: $(top)"
echo "composer pid now: $(a pidof android.hardware.graphics.composer@2.1-service) (was $hwc)"
