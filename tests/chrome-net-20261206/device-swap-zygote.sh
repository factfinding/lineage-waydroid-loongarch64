#!/bin/bash
# On the device as root (user choice 2026-12-06: "编完直接换上验证"): replace
# the YUV pair (system 6cff4095 / vendor 73f95b6e) with the pair rebuilt for
# the Berberis zygote fix (frameworks/libs/binary_translation 91d9bd3d,
# library dd4000a0; vendor.img is unchanged) from ~/下载/waydroid-v0.3.0,
# install the matching waydroid-desktop deb, restart Android as noctis and
# check it. Android data is not touched; the overlay is already empty.
# Rollback: stop the session as noctis and waydroid-container, copy
# images/system.img and images/vendor.img from the printed backup back to
# /etc/waydroid-extra/images/, start.
set -eu
W=/var/lib/waydroid
P=$W/lxc
IMAGES=/etc/waydroid-extra/images
DL=/home/noctis/下载/waydroid-v0.3.0
OLDSYS=6cff4095c21d0d350c8d928a1ce4ae0fddaa53f52c6f729dd210fdda537851a4
SYS=e96dfa65b209e6b9322b262e20b2015f672e8a34d6d70b8402565c21d8551a0c
VEN=73f95b6e1539e6196cf24018075340cc8a4a0a4dbeb412a8ff563e072b5b4e59
SYSZ=8dfcc8d0e8d1d410b06b3ee47f444661f42e76e4b512ea5025a7495ec91f6717
LIB=dd4000a0
DEB=$DL/waydroid-desktop_0.9.2_aosc_loongarch64.deb
DEBSHA=ba1a3b91222157d50b3cedcd4b8ddb59f178fdd3d9a7a8f7d4ef6fa6da1e49ee
a() { timeout 60 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
u() {
    runuser -u noctis -- env XDG_RUNTIME_DIR=/run/user/1000 \
        DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus WAYLAND_DISPLAY=wayland-0 \
        DISPLAY=:0 XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=KDE "$@"
}
state() { lxc-info -P $P -n waydroid -sH 2>/dev/null || echo STOPPED; }
check() { [ "$(sha256sum "$1" | cut -c1-64)" = "$2" ] || { echo "hash mismatch: $1" >&2; exit 1; }; }

echo "== verify and unpack the new system image"
check $IMAGES/system.img $OLDSYS
check $IMAGES/vendor.img $VEN
check $DL/system.img.zst $SYSZ
check $DEB $DEBSHA
[ -z "$(find $W/overlay $W/overlay_rw -type f 2>/dev/null | head -1)" ] || { echo "overlay not empty" >&2; exit 1; }
df -h $W $IMAGES | tail -n +2
zstd -dc -q $DL/system.img.zst > $IMAGES/.system.img.new
check $IMAGES/.system.img.new $SYS
chmod 644 $IMAGES/.system.img.new
echo "system image verified; vendor.img stays $(echo $VEN | cut -c1-8)"

echo "== stop Android ($(state))"
[ "$(state)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1 || true
u waydroid session stop || true
for _ in $(seq 60); do
    s=$(state); [ "$s" != RUNNING ] && [ "$s" != FROZEN ] && break; sleep 1
done
systemctl stop waydroid-container
[ "$(state)" = STOPPED ] || { echo "LXC is $(state)" >&2; exit 1; }
if mountpoint -q $W/rootfs; then echo "$W/rootfs is still mounted" >&2; exit 1; fi

bk=$W/deploy-backups/$(date +%Y%m%d-%H%M%S)-v0.3.0-zygote-images
mkdir -p "$bk/images"
cp -a $IMAGES/system.img $IMAGES/vendor.img "$bk/images/"
(cd "$bk/images" && sha256sum system.img vendor.img) > "$bk/images.sha256"
(cd $IMAGES && sha256sum system.img vendor.img) | diff - "$bk/images.sha256"
for config in waydroid.cfg waydroid_base.prop waydroid.prop; do
    if [ -f $W/$config ]; then cp -a $W/$config "$bk/"; fi
done
echo "Before: the YUV pair (system 6cff4095, vendor 73f95b6e), empty overlay. Rollback: copy images/*.img back to $IMAGES." > "$bk/README"
echo "backup: $bk"
cat "$bk/images.sha256"

mv $IMAGES/.system.img.new $IMAGES/system.img
(cd $IMAGES && sha256sum system.img vendor.img)

echo "== waydroid-desktop deb"
dpkg -i $DEB > /root/desktop-dpkg-zygote.log 2>&1 || { tail -5 /root/desktop-dpkg-zygote.log; exit 1; }
echo "desktop pairs the new system image: $(grep -c $SYS /usr/share/waydroid-desktop/release.json || true)"

echo "== start Android as noctis"
systemctl start waydroid-container
u setsid -f waydroid session start > /root/zygote-images-session.log 2>&1 < /dev/null
for i in $(seq 300); do
    [ "$(state)" = RUNNING ] && [ "$(a getprop sys.boot_completed 2>/dev/null)" = 1 ] && break
    sleep 1
done
echo "boot_completed after ${i} s"

echo "== checks"
echo "incremental: $(a getprop ro.build.version.incremental)"
have=$(a sha256sum /system/lib64/libberberis_arm64.so | cut -c1-64)
echo "translator ${have:0:8}: $(case $have in $LIB*) echo tested library ;; *) echo UNEXPECTED ;; esac)"
echo "background_gear_up: $(a getprop berberis.background_gear_up), aot_dir: '$(a getprop berberis.aot_dir)'"
echo "screen_off_timeout: $(a settings get system screen_off_timeout)"
echo "crash buffer:"; a logcat -d -b crash | tail -5 | cut -c1-200 || true
