#!/bin/bash
# On the device as root (user-approved 2026-12-06: "直接在设备上换成新镜像对、
# 移除 overlay"): replace the run-3 pair (a042ca7f / 5ba291c7) with the
# December 6 pair from ~/下载/waydroid-v0.3.0, move the three Mesa files of
# the vendor overlay into the backup, install the matching waydroid-desktop
# deb, restart Android as noctis and check it. Android data is not touched.
# Rollback: stop the session as noctis and waydroid-container, copy
# images/system.img and images/vendor.img from the printed backup back to
# /etc/waydroid-extra/images/ (and the overlay files back if wanted), start.
set -eu
W=/var/lib/waydroid
P=$W/lxc
IMAGES=/etc/waydroid-extra/images
DL=/home/noctis/下载/waydroid-v0.3.0
SYS=5d1ff2fc2a42eb2c4e28300f27d2b31a4cbb25d3e5bea8f50ff24539c8f3747c
VEN=fb8faa4a9b422f4757453ab7f9f41f84c5ae0a23bb7687c7138bb584748360c6
SYSZ=6ea60dabc3de4358773dbdb2d86e861586eab5df0e613c24ef2b0358a83ed53e
VENZ=04ab86f9447bd1871657e94523274741f3bb563700ee503bdc7641af68881860
DEB=$DL/waydroid-desktop_0.9.2_aosc_loongarch64.deb
DEBSHA=4fbede54d8927affd441f10f3a98ebe9b5b78a1c23b41cffaa4c3586146604b2
R=/data/local/tmp/vulkan-identity-20261206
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

bk=$W/deploy-backups/$(date +%Y%m%d-%H%M%S)-v0.3.0-identity-images
mkdir -p "$bk/images" "$bk/overlay-vendor"
cp -a $IMAGES/system.img $IMAGES/vendor.img "$bk/images/"
(cd "$bk/images" && sha256sum system.img vendor.img) > "$bk/images.sha256"
(cd $IMAGES && sha256sum system.img vendor.img) | diff - "$bk/images.sha256"
for config in waydroid.cfg waydroid_base.prop waydroid.prop; do
    if [ -f $W/$config ]; then cp -a $W/$config "$bk/"; fi
done
cp -a $W/overlay/vendor/. "$bk/overlay-vendor/"
rm -f $W/overlay/vendor/lib64/libgallium_dri.so $W/overlay/vendor/lib64/hw/vulkan.radeon.so $W/overlay/vendor/etc/drirc
find $W/overlay/vendor -mindepth 1 -type d -empty -delete
echo "backup: $bk"
cat "$bk/images.sha256"
echo "vendor overlay files left: $(find $W/overlay/vendor -type f | wc -l)"

mv $IMAGES/.system.img.new $IMAGES/system.img
mv $IMAGES/.vendor.img.new $IMAGES/vendor.img
(cd $IMAGES && sha256sum system.img vendor.img)

echo "== waydroid-desktop deb"
dpkg -i $DEB > /root/desktop-dpkg-identity.log 2>&1 || { tail -5 /root/desktop-dpkg-identity.log; exit 1; }
echo "desktop pairs the new system image: $(grep -c $SYS /usr/share/waydroid-desktop/release.json || true)"

echo "== start Android as noctis"
systemctl start waydroid-container
u setsid -f waydroid session start > /root/identity-images-session.log 2>&1 < /dev/null
for i in $(seq 300); do
    [ "$(state)" = RUNNING ] && [ "$(a getprop sys.boot_completed 2>/dev/null)" = 1 ] && break
    sleep 1
done
echo "boot_completed after ${i} s"

echo "== checks"
a getprop ro.build.version.incremental
a sha256sum /vendor/lib64/libgallium_dri.so /vendor/lib64/hw/vulkan.radeon.so /vendor/etc/drirc
echo "screen_off_timeout: $(a settings get system screen_off_timeout)"
mark=$(a date '+%m-%d %H:%M:%S.000')
a setprop persist.waydroid.gpu_identity.com.test.gpuidentity mali-g710
a $R/com.test.gpuidentity | cut -c1-200
a setprop persist.waydroid.gpu_identity.com.test.gpuidentity ""
a $R/com.miHoYo.ys.bilibili | cut -c1-200
a logcat -d -v time -T "$mark" | grep 'radv: ' | sed -E 's/^[0-9-]+ [0-9:.]+ //' | cut -c1-200
echo "crash buffer:"; a logcat -d -b crash | tail -5 | cut -c1-200 || true
