#!/bin/bash
# On the AOSC host as root: click 启动 Android at (X, Y) in the control
# center, wait up to 600 s for boot_completed, then report the keyguard,
# the lock setting and the power state (t10-power.sh, t10-lock.sh).
# t11-boot.sh X Y
set -u
cd "$(dirname "$0")"
start=$(date +%s)
CLICK_WAIT=2 bash click.sh "$1" "$2" t11-boot-0.png >/dev/null 2>&1
while [ $(($(date +%s) - start)) -lt 600 ]; do
    sleep 10
    b=$(bash vm.sh ssh 's=$(lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH 2>/dev/null); [ "$s" = RUNNING ] && timeout -s KILL 10 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/getprop sys.boot_completed; true' 2>/dev/null | tr -d '\r')
    [ "$b" = 1 ] && break
done
echo "boot_completed=$b after $(($(date +%s) - start)) s ($(date +%T))"
sleep 20
bash vm.sh run t10-power.sh
bash vm.sh run t10-lock.sh
bash vm.sh ssh 'timeout -s KILL 10 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/getprop ro.build.version.incremental'
