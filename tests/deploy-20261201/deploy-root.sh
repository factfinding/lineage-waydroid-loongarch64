#!/bin/bash
# Root part: back up and replace the Berberis library overlay. No switch is
# persisted (berberis.aot_rejection_cache stays off); waydroid.cfg and
# waydroid_base.prop are only backed up. The Waydroid user session must be
# stopped.
set -eu
lib_src=/home/noctis/libberberis_arm64-candidate.so
lib_dst=/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so
backup=/var/lib/waydroid/deploy-backups/$(date +%Y%m%d-%H%M%S)-aot-rejection
date
test -s "$lib_src"
mkdir -p "$backup"
cp -a "$lib_dst" "$backup/libberberis_arm64.so"
cp -a /var/lib/waydroid/waydroid.cfg "$backup/waydroid.cfg.before"
cp -a /var/lib/waydroid/waydroid_base.prop "$backup/waydroid_base.prop.before"
systemctl stop waydroid-container
install -o root -g root -m 0644 "$lib_src" "$lib_dst"
restorecon "$lib_dst" 2>/dev/null || true
systemctl start waydroid-container
echo "DEPLOY_BACKUP=$backup"
sha256sum "$backup/libberberis_arm64.so" "$lib_dst"
