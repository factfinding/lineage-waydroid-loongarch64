#!/bin/bash
# On the dev box: in the Debian test VM, click 启动 Android at (X, Y) in the
# control center (through the AOSC host's click.sh), wait up to 900 s for
# boot_completed (through the guest SSH helper), then report the window
# properties, the keyguard, the power state and the setup state, and save a
# screenshot as NAME.png in the VM directory on the host.
# d2-boot.sh X Y NAME
set -u
here=$(cd "$(dirname "$0")" && pwd)
g() { sh "$HOME/aosp-la64/logs/debian-loong64-vm-20261017/guest-ssh" "$@"; }
host() { ssh la64-root "cd /data/libvirt/install/aosc-desktop-test && VM_DIR=/data/libvirt/install/debian-loong64-test VM_NAME=debian-loong64-test $*"; }
start=$(date +%s)
host "CLICK_WAIT=2 bash click.sh $1 $2 /data/libvirt/install/debian-loong64-test/$3-0.png" > /dev/null 2>&1
b=""
while [ $(($(date +%s) - start)) -lt 900 ]; do
    sleep 15
    b=$(g 's=$(lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH 2>/dev/null); [ "$s" = RUNNING ] && timeout -s KILL 10 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/getprop sys.boot_completed; true' 2>/dev/null | tr -d '\r')
    [ "$b" = 1 ] && break
done
echo "boot_completed=$b after $(($(date +%s) - start)) s ($(date +%T))"
sleep 20
g "bash -s" < "$here/t10-power.sh"
g "bash -s" < "$here/t10-lock.sh"
g 'for p in ro.build.version.incremental persist.sys.device_provisioned; do echo "$p=$(timeout -s KILL 10 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/getprop $p)"; done; waydroid status | head -3'
host "bash vm.sh screenshot /data/libvirt/install/debian-loong64-test/$3.png" > /dev/null 2>&1
scp -q "la64-root:/data/libvirt/install/debian-loong64-test/$3.png" "$HOME/aosp-la64/logs/release-v0.3.0/debian-$3.png"
