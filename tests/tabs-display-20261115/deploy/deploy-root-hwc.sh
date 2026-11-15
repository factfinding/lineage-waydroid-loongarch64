#!/bin/bash
# Root part: back up and replace the Berberis library and the hwcomposer
# overlay (user-approved 2026-11-15). The Waydroid user session must be stopped.
set -eu
lib_src=/home/noctis/libberberis_arm64-candidate.so
hwc_src=/home/noctis/hwcomposer.waydroid-candidate.so
lib_dst=/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so
hwc_dst=/var/lib/waydroid/overlay_rw/vendor/lib64/hw/hwcomposer.waydroid.so
backup=/var/lib/waydroid/deploy-backups/$(date +%Y%m%d-%H%M%S)-workers-hwc
date
test -s "$lib_src"
test -s "$hwc_src"
mkdir -p "$backup"
cp -a "$lib_dst" "$backup/libberberis_arm64.so"
cp -a "$hwc_dst" "$backup/hwcomposer.waydroid.so"
systemctl stop waydroid-container
install -o root -g root -m 0644 "$lib_src" "$lib_dst"
install -o root -g root -m 0644 "$hwc_src" "$hwc_dst"
restorecon "$lib_dst" "$hwc_dst" 2>/dev/null || true
systemctl start waydroid-container
echo "DEPLOY_BACKUP=$backup"
sha256sum "$backup/libberberis_arm64.so" "$backup/hwcomposer.waydroid.so" "$lib_dst" "$hwc_dst"
