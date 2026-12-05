#!/bin/bash
# On the LA64 device as root: install the v0.3.0 image pair the way the
# release notes tell users to upgrade (user-approved validation, 2026-12-02).
#
#   device-install-images.sh SYSTEM_IMG VENDOR_IMG SYSTEM_SHA VENDOR_SHA
#
# Requires the noctis session to be stopped already. Stops the container
# service, checks that LXC is STOPPED and rootfs unmounted, then backs up the
# live images, the three config files and the whole overlay_rw/overlay_work
# directories (moved, not copied, so no old component masks the new image),
# creates empty overlays and installs the pair. Android data is not touched.
# Rollback: stop again, move the new images and overlays aside, and restore
# images/, overlay_rw/ and overlay_work/ from the printed backup path.
set -eu
system_src=${1:?system.img} vendor_src=${2:?vendor.img}
system_sha=${3:?system sha256} vendor_sha=${4:?vendor sha256}
W=/var/lib/waydroid
IMAGES=/etc/waydroid-extra/images

echo "$(sha256sum "$system_src" | cut -c1-64)" | grep -qx "$system_sha"
echo "$(sha256sum "$vendor_src" | cut -c1-64)" | grep -qx "$vendor_sha"
echo "candidate pair verified"

if pgrep -u noctis -f "waydroid session start" > /dev/null; then
    echo "the noctis session is still running; stop it as noctis first" >&2
    exit 1
fi
systemctl stop waydroid-container
state=$(lxc-info -P $W/lxc -n waydroid -sH)
[ "$state" = "STOPPED" ] || { echo "LXC is $state" >&2; exit 1; }
if mountpoint -q $W/rootfs; then
    echo "$W/rootfs is still mounted" >&2
    exit 1
fi

backup=$W/deploy-backups/$(date +%Y%m%d-%H%M%S)-v0.3.0-images
mkdir -p "$backup/images"
cp -a $IMAGES/system.img $IMAGES/vendor.img "$backup/images/"
for config in waydroid.cfg waydroid_base.prop waydroid.prop; do
    if [ -f $W/$config ]; then cp -a $W/$config "$backup/"; fi
done
(cd "$backup/images" && sha256sum system.img vendor.img) > "$backup/images.sha256"
(cd $IMAGES && sha256sum system.img vendor.img) | diff - "$backup/images.sha256"
for directory in overlay_rw overlay_work; do
    if [ -d $W/$directory ]; then mv $W/$directory "$backup/"; fi
done
mkdir -p $W/overlay_rw/system $W/overlay_rw/vendor $W/overlay_work/system $W/overlay_work/vendor
echo "DEPLOY_BACKUP=$backup"

install -o root -g root -m 0644 "$system_src" $IMAGES/system.img.v030-new
install -o root -g root -m 0644 "$vendor_src" $IMAGES/vendor.img.v030-new
mv $IMAGES/system.img.v030-new $IMAGES/system.img
mv $IMAGES/vendor.img.v030-new $IMAGES/vendor.img
(cd $IMAGES && sha256sum system.img vendor.img)
grep -E "^images_path" $W/waydroid.cfg
systemctl start waydroid-container
systemctl is-active waydroid-container
