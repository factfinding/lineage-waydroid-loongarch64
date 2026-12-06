#!/bin/bash
# On the device as root, after the swap to the rebuilt pair (composer from
# vendor.img): start Hongguo, open a series from the home feed and wait for
# the series player. Then run device-cache-check.sh with the run directory $1.
set -u
P=/var/lib/waydroid/lxc
G=com.phoenix.read
a() { timeout 40 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
u() {
    runuser -u noctis -- env XDG_RUNTIME_DIR=/run/user/1000 \
        DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-0 \
        DISPLAY=:0 XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=KDE "$@"
}
top() { a dumpsys activity activities 2>/dev/null | grep -m1 topResumedActivity | grep -o '[a-zA-Z.]*/[a-zA-Z.]*' || true; }
[ "$(lxc-info -P $P -n waydroid -sH)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1
u timeout 60 waydroid app launch $G
for i in $(seq 9); do
    sleep 10
    t=$(top); echo "t=$((i * 10)) s: top $t"
    case "$t" in *SplashActivity|*MainFragmentActivity) break ;; esac
done
sleep 20
# One tap only: a second tap would land on the player and pause it.
a input tap 900 885
for i in $(seq 9); do
    sleep 10
    t=$(top); echo "series t=$((i * 10)) s: top $t"
    case "$t" in *ShortSeriesActivity) break ;; esac
done
sleep 10
bash /root/yuv-dmabuf-20261206/device-cache-check.sh "$1"
