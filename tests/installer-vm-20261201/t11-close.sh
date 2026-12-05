#!/bin/bash
# In the VM as root (test VM only): close the open application (force-stop
# PACKAGE) so that no Waydroid window is open, then wait up to $2 s for
# Android to suspend itself (container FROZEN).
# t11-close.sh PACKAGE [SECONDS]
set -u
attach() { timeout -s KILL 20 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -v PATH=/system/bin:/system/xbin:/vendor/bin -- "$@"; }
attach /system/bin/am force-stop "$1"
sleep 3
for p in waydroid.open_windows waydroid.active_apps; do echo "$p=$(attach /system/bin/getprop $p)"; done
start=$(date +%s)
echo "closed $(date +%T)"
while [ $(($(date +%s) - start)) -lt "${2:-240}" ]; do
    s=$(lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH)
    if [ "$s" = FROZEN ]; then
        echo "FROZEN after $(($(date +%s) - start)) s at $(date +%T)"
        exit 0
    fi
    sleep 5
done
echo "still $s after ${2:-240} s"
exit 1
