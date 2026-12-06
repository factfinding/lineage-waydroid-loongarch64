#!/bin/bash
# On the device as root (user request 2026-12-06: "编完直接在设备上换新镜像对、
# 移除 overlay"): replace the December 6 pair (5d1ff2fc / fb8faa4a) with the
# pair rebuilt for the YUV composer (hardware/waydroid b52a7d9) from
# ~/下载/waydroid-v0.3.0, move the overlay composer 5683e3c9 into the backup,
# install the matching waydroid-desktop deb, restart Android as noctis and
# check it. Android data is not touched.
# Rollback: stop the session as noctis and waydroid-container, copy
# images/system.img and images/vendor.img from the printed backup back to
# /etc/waydroid-extra/images/ (and the overlay composer back if wanted), start.
set -eu
W=/var/lib/waydroid
P=$W/lxc
IMAGES=/etc/waydroid-extra/images
DL=/home/noctis/下载/waydroid-v0.3.0
SYS=6cff4095c21d0d350c8d928a1ce4ae0fddaa53f52c6f729dd210fdda537851a4
VEN=73f95b6e1539e6196cf24018075340cc8a4a0a4dbeb412a8ff563e072b5b4e59
SYSZ=d13e15e7cc896e2259c762da6ce94d8a6fc4248fa35e2b2feb5a3355d58c8b72
VENZ=fa2d931a3bfda2b0b377d709b5cd792e9121726ab4fef4dabe10385d946b8509
HWC=5683e3c9b6ffd67a5dbb287f8e8c6735073d71a362e77979a55261e437115358
DEB=$DL/waydroid-desktop_0.9.2_aosc_loongarch64.deb
DEBSHA=8c4cb22883da0ae19ec55b9e96f02fdece759f2a9d6d060687f88c6c6c0403b6
OVL=$W/overlay/vendor/lib64/hw/hwcomposer.waydroid.so
a() { timeout 60 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
u() {
    runuser -u noctis -- env XDG_RUNTIME_DIR=/run/user/1000 \
        DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-0 \
        DISPLAY=:0 XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=KDE "$@"
}
state() { lxc-info -P $P -n waydroid -sH 2>/dev/null || echo STOPPED; }
check() { [ "$(sha256sum "$1" | cut -c1-64)" = "$2" ] || { echo "hash mismatch: $1" >&2; exit 1; }; }

echo "== verify and unpack the new pair"
check $DL/system.img.zst $SYSZ
check $DL/vendor.img.zst $VENZ
check $DEB $DEBSHA
check $OVL $HWC
zstd -dc -q $DL/system.img.zst > $IMAGES/.system.img.new
zstd -dc -q $DL/vendor.img.zst > $IMAGES/.vendor.img.new
check $IMAGES/.system.img.new $SYS
check $IMAGES/.vendor.img.new $VEN
chmod 644 $IMAGES/.system.img.new $IMAGES/.vendor.img.new
echo "pair verified"

echo "== stop Android ($(state))"
[ "$(state)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1 || true
u waydroid session stop || true
for _ in $(seq 60); do
    s=$(state); [ "$s" != RUNNING ] && [ "$s" != FROZEN ] && break; sleep 1
done
systemctl stop waydroid-container
[ "$(state)" = STOPPED ] || { echo "LXC is $(state)" >&2; exit 1; }
if mountpoint -q $W/rootfs; then echo "$W/rootfs is still mounted" >&2; exit 1; fi

bk=$W/deploy-backups/$(date +%Y%m%d-%H%M%S)-v0.3.0-yuv-images
mkdir -p "$bk/images" "$bk/overlay-vendor"
cp -a $IMAGES/system.img $IMAGES/vendor.img "$bk/images/"
(cd "$bk/images" && sha256sum system.img vendor.img) > "$bk/images.sha256"
(cd $IMAGES && sha256sum system.img vendor.img) | diff - "$bk/images.sha256"
for config in waydroid.cfg waydroid_base.prop waydroid.prop; do
    if [ -f $W/$config ]; then cp -a $W/$config "$bk/"; fi
done
cp -a $W/overlay/vendor/. "$bk/overlay-vendor/"
rm -f $OVL
find $W/overlay/vendor -mindepth 1 -type d -empty -delete
echo "Before: the December 6 pair and the overlay composer 5683e3c9 (overlay-vendor/). Rollback: copy images/*.img back to $IMAGES." > "$bk/README"
echo "backup: $bk"
cat "$bk/images.sha256"
echo "overlay files left: $(find $W/overlay $W/overlay_rw -type f 2>/dev/null | wc -l)"

mv $IMAGES/.system.img.new $IMAGES/system.img
mv $IMAGES/.vendor.img.new $IMAGES/vendor.img
(cd $IMAGES && sha256sum system.img vendor.img)

echo "== waydroid-desktop deb"
dpkg -i $DEB > /root/desktop-dpkg-yuv.log 2>&1 || { tail -5 /root/desktop-dpkg-yuv.log; exit 1; }
echo "desktop pairs the new system image: $(grep -c $SYS /usr/share/waydroid-desktop/release.json || true)"

echo "== start Android as noctis"
systemctl start waydroid-container
u setsid -f waydroid session start > /root/yuv-images-session.log 2>&1 < /dev/null
for i in $(seq 300); do
    [ "$(state)" = RUNNING ] && [ "$(a getprop sys.boot_completed 2>/dev/null)" = 1 ] && break
    sleep 1
done
echo "boot_completed after ${i} s"

echo "== checks"
echo "incremental: $(a getprop ro.build.version.incremental)"
a sha256sum /vendor/lib64/hw/hwcomposer.waydroid.so
echo "image composer = tested overlay composer: $([ "$(a sha256sum /vendor/lib64/hw/hwcomposer.waydroid.so | cut -c1-64)" = $HWC ] && echo yes || echo no)"
echo "screen_off_timeout: $(a settings get system screen_off_timeout)"
echo "composer pid: $(a pidof android.hardware.graphics.composer@2.1-service)"
echo "crash buffer:"; a logcat -d -b crash | tail -5 | cut -c1-200 || true
