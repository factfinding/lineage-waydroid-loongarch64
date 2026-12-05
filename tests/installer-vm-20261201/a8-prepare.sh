#!/bin/bash
# On the dev box: puts the frozen-time / host time zone v0.3.0 pair
# (images-v0.3.0-20261205b on the device host) and a rebuilt AOSC desktop deb
# into the AOSC test VM, replaces the image pair keeping /var/lib/waydroid/data
# (t10-images.sh) and upgrades the desktop (t9-upgrade.sh), as user tester.
# a8-prepare.sh DEB
set -eu
deb=$1
name=$(basename "$deb")
src=/data/libvirt/install/images-v0.3.0-20261205b
vm=/data/libvirt/install/aosc-desktop-test
host() { ssh la64-root "cd $vm && $*"; }
scp -q "$deb" "la64-root:$vm/$name"
scp -q "$(dirname "$0")/t10-images.sh" "$(dirname "$0")/t9-upgrade.sh" "la64-root:$vm/"
host "bash vm.sh ssh 'df -h / | tail -1; mkdir -p /root/images-20261205b'"
for f in SHA256SUMS-images SHA256SUMS-zst vendor.img.zst system.img.zst; do
    host "bash vm.sh put $src/$f /root/images-20261205b/$f"
done
host "bash vm.sh ssh 'cd /root/images-20261205b && sha256sum -c SHA256SUMS-zst'"
host "bash vm.sh put $vm/$name /root/$name"
host "bash vm.sh ssh 'sha256sum /root/$name'"
host "bash vm.sh run t10-images.sh /root/images-20261205b tester"
host "bash vm.sh run t9-upgrade.sh /root/$name tester"
host "bash vm.sh ssh 'waydroid status | head -2; pgrep -a -u tester -f waydroid-desktop/electron/electron | head -1'"
# t9-upgrade.sh starts the control center through su when none was running;
# restart it in a user scope with the software UI, as in the earlier runs.
scp -q "$(dirname "$0")/t11-relaunch.sh" "la64-root:$vm/"
host "bash vm.sh run t11-relaunch.sh tester"
