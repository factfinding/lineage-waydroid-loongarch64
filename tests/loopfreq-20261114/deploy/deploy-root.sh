#!/bin/bash
# DEVICE.md "Deploy a Berberis candidate", root part, with a named backup.
# The Waydroid user session must already be stopped.
set -eu
src=/home/noctis/libberberis_arm64-candidate.so
dst=/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so
backup=/var/lib/waydroid/deploy-backups/$(date +%Y%m%d-%H%M%S)-loopfreq-eager
date
test -s "$src"
mkdir -p "$backup"
if [ -e "$dst" ]; then cp -a "$dst" "$backup/libberberis_arm64.so"; fi
systemctl stop waydroid-container
install -o root -g root -m 0644 "$src" "$dst"
restorecon "$dst" 2>/dev/null || true
systemctl start waydroid-container
echo "DEPLOY_BACKUP=$backup"
sha256sum "$backup/libberberis_arm64.so" "$src" "$dst"
