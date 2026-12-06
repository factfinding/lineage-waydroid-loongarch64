#!/bin/bash
# On the device as root (user-approved 2026-12-06: "同意，部署到设备上"): put
# the composer that submits every plane of a YUV buffer (hardware/waydroid,
# uncommitted) into the vendor overlay, restart Android as noctis, then start
# Hongguo, which killed the composer at 13:57 (KWin: "importing the supplied
# dmabufs failed"), and watch the composer for 90 s. Rollback: stop the
# session as noctis, remove overlay/vendor/lib64/hw/hwcomposer.waydroid.so,
# start the session.
set -eu
W=/var/lib/waydroid
P=$W/lxc
D=/root/yuv-dmabuf-20261206
HWC=11b350af34bc496cdd29cfe5dbb969f54c8f0e663f3245180a48919001a479fa
G=com.phoenix.read
a() { timeout 40 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
u() {
    runuser -u noctis -- env XDG_RUNTIME_DIR=/run/user/1000 \
        DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-0 \
        DISPLAY=:0 XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=KDE "$@"
}
state() { lxc-info -P $P -n waydroid -sH 2>/dev/null || echo STOPPED; }
[ "$(sha256sum $D/hwcomposer.waydroid.so | cut -c1-64)" = $HWC ] || { echo "hash mismatch" >&2; exit 1; }

echo "== stop Android ($(state))"
[ "$(state)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1 || true
u waydroid session stop || true
for _ in $(seq 60); do
    s=$(state); [ "$s" != RUNNING ] && [ "$s" != FROZEN ] && break; sleep 1
done
echo "state: $(state)"

bk=$W/deploy-backups/$(date +%Y%m%d-%H%M%S)-hwc-yuv-planes
mkdir -p "$bk"
echo "Vendor overlay before the YUV plane composer: $(find $W/overlay/vendor -type f | wc -l) files (empty since 20261206-130414). Rollback: remove overlay/vendor/lib64/hw/hwcomposer.waydroid.so." > "$bk/README"
cp -a $W/overlay/vendor/. "$bk/" 2>/dev/null || true
install -D -m 644 $D/hwcomposer.waydroid.so $W/overlay/vendor/lib64/hw/hwcomposer.waydroid.so
echo "backup: $bk"
sha256sum $W/overlay/vendor/lib64/hw/hwcomposer.waydroid.so

echo "== start Android as noctis"
u setsid -f waydroid session start > /root/hwc-yuv-session.log 2>&1 < /dev/null
for i in $(seq 300); do
    [ "$(state)" = RUNNING ] && [ "$(a getprop sys.boot_completed 2>/dev/null)" = 1 ] && break
    sleep 1
done
echo "boot_completed after ${i} s"
a sha256sum /vendor/lib64/hw/hwcomposer.waydroid.so
sleep 10
echo "composer pid: $(a pidof android.hardware.graphics.composer@2.1-service)"

echo "== Hongguo for 90 s"
mark=$(a date '+%m-%d %H:%M:%S.000')
u timeout 60 waydroid app launch $G
for i in $(seq 9); do
    sleep 10
    top=$(a dumpsys activity activities | grep -m1 topResumedActivity | grep -o '[a-zA-Z.]*/[a-zA-Z.]*' || true)
    echo "t=$((i * 10)) s: composer $(a pidof android.hardware.graphics.composer@2.1-service || true) app $(a pidof $G || true) top $top"
done
a logcat -d -v time -T "$mark" > $D/hongguo-fixed.txt || true
a logcat -d -b crash -v time -T "$mark" > $D/hongguo-fixed-crash.txt || true
echo "== composer lines"
grep -E 'wayland-hwc|hwcomposer|create_dmabuf_wl_buffer' $D/hongguo-fixed.txt | grep -v -E 'sleep for' | cut -c1-200 | head -30 || true
echo "== video decoder lines: $(grep -c -E 'ByteVC[12]_dec' $D/hongguo-fixed.txt || true)"
echo "== crash buffer"
cut -c1-200 $D/hongguo-fixed-crash.txt | head -10
echo "== KWin errors in the last 100 s"
journalctl --since "-100s" --no-pager -o short-precise | grep -E 'kwin.*(error|client communication)' | cut -c1-200 | head || true
a screencap -p /data/local/tmp/hg-fixed.png || true
a cat /data/local/tmp/hg-fixed.png > $D/hongguo-fixed.png || true
