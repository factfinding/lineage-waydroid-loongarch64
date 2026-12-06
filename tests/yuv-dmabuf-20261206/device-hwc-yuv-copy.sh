#!/bin/bash
# On the device as root (user request 2026-12-06: "按 GPU 转换的方案做吧"):
# replace the overlay composer 11b350af (all YUV planes, KWin draws YV12 red)
# with ff89d44b, which shows YUV buffers as RGBA copies rendered by Android's
# EGL. Restart Android as noctis, open a Hongguo series from the home feed,
# and compare SurfaceFlinger's and KWin's screenshots of the same moment.
# Rollback: stop the session as noctis, copy hwcomposer.waydroid.so from the
# printed backup back to overlay/vendor/lib64/hw/ (or remove it), start.
set -eu
W=/var/lib/waydroid
P=$W/lxc
D=/root/yuv-dmabuf-20261206
O=$D/run4
HWC=ff89d44b56d1ef6624c06439222de49593c61643f74366488687728de872c119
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
cpu() { awk '{print $14 + $15}' /proc/$1/stat; }
[ "$(sha256sum $D/hwcomposer-copy.so | cut -c1-64)" = $HWC ] || { echo "hash mismatch" >&2; exit 1; }
mkdir -p $O

echo "== stop Android ($(state))"
[ "$(state)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1 || true
u waydroid session stop || true
for _ in $(seq 60); do
    s=$(state); [ "$s" != RUNNING ] && [ "$s" != FROZEN ] && break; sleep 1
done
echo "state: $(state)"
bk=$W/deploy-backups/$(date +%Y%m%d-%H%M%S)-hwc-yuv-copy
mkdir -p "$bk"
cp -a $OVL "$bk/"
echo "Overlay composer before the YUV RGBA copies: 11b350af (all YUV planes). Rollback: copy hwcomposer.waydroid.so back to overlay/vendor/lib64/hw/." > "$bk/README"
install -m 644 $D/hwcomposer-copy.so $OVL
echo "backup: $bk"
sha256sum "$bk/hwcomposer.waydroid.so" $OVL

echo "== start Android as noctis"
u setsid -f waydroid session start > /root/hwc-yuv-copy-session.log 2>&1 < /dev/null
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
sleep 15
c0=$(cpu $hwc_host); sleep 20; c1=$(cpu $hwc_host)
echo "composer CPU over 20 s of playback: $(( (c1 - c0) * 100 / (20 * $(getconf CLK_TCK)) ))% of one core"
rm -f /tmp/kwin-run4.png
a screencap -p /data/local/tmp/run4.png &
u timeout 20 spectacle -b -n -f -o /tmp/kwin-run4.png > /dev/null 2>&1
wait
a cat /data/local/tmp/run4.png > $O/android.png
cp /tmp/kwin-run4.png $O/kwin.png || true

a logcat -d -v time -T "$mark" > $O/main.txt || true
a logcat -d -b crash -v time -T "$mark" > $O/crash.txt || true
echo "== composer lines"
grep -E 'wayland-hwc|E/hwcomposer|create_dmabuf_wl_buffer|create_converted_yuv_buffer|egl_convert_yuv|YUV conversion' $O/main.txt | cut -c1-200 | head -20
echo "copies: $(grep -c 'shown as an RGBA copy' $O/main.txt)"
echo "== SurfaceView buffer formats"
a dumpsys SurfaceFlinger 2>/dev/null | grep -o 'w/h:[0-9x]*, usage: 0x[0-9a-f]*, req fmt:[0-9]*' | sort | uniq -c
echo "== crash buffer"
cut -c1-200 $O/crash.txt | head -10
echo "== KWin errors"
journalctl --since "-5min" --no-pager -o short-precise | grep -E 'kwin.*(error|client communication)' | cut -c1-200 | head
echo "composer pid now: $(a pidof android.hardware.graphics.composer@2.1-service)"
