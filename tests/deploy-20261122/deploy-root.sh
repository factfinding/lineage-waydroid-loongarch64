#!/bin/bash
# Root part: back up and replace the Berberis library overlay, then persist
# the four P1.4 switches (persist-p14-switches.py). The Waydroid user session
# must be stopped.
set -eu
lib_src=/home/noctis/libberberis_arm64-candidate.so
lib_dst=/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so
backup=/var/lib/waydroid/deploy-backups/$(date +%Y%m%d-%H%M%S)-p14-syslibs
date
test -s "$lib_src"
test -s /root/persist-p14-switches.py
mkdir -p "$backup"
cp -a "$lib_dst" "$backup/libberberis_arm64.so"
cp -a /var/lib/waydroid/waydroid.cfg "$backup/waydroid.cfg.before"
cp -a /var/lib/waydroid/waydroid_base.prop "$backup/waydroid_base.prop.before"
systemctl stop waydroid-container
install -o root -g root -m 0644 "$lib_src" "$lib_dst"
restorecon "$lib_dst" 2>/dev/null || true
python3 /root/persist-p14-switches.py
systemctl start waydroid-container
echo "DEPLOY_BACKUP=$backup"
sha256sum "$backup/libberberis_arm64.so" "$lib_dst"
