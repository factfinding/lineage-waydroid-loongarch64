#!/bin/bash
# In the VM as root (test VM only): Android is frozen again as soon as it is
# thawed. Keep thawing it from a loop while turning off Waydroid's suspend
# (persist.waydroid.suspend=false), so that its logs can be read; then save
# the PowerManagerService / Waydroid lines since $1 (Android time). Restore
# with `setprop persist.waydroid.suspend true` (the default on kernels >= 4.9).
set -u
since=${1:-21:42}
attach() { timeout -s KILL 20 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -v PATH=/system/bin:/system/xbin:/vendor/bin -- "$@"; }
( for _ in $(seq 400); do lxc-unfreeze -P /var/lib/waydroid/lxc -n waydroid 2>/dev/null; sleep 0.05; done ) &
thaw=$!
attach /system/bin/setprop persist.waydroid.suspend false
echo "setprop exit $?"
sleep 1
kill "$thaw" 2>/dev/null; wait "$thaw" 2>/dev/null
lxc-unfreeze -P /var/lib/waydroid/lxc -n waydroid
sleep 3
echo "state $(lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH) suspend=$(attach /system/bin/getprop persist.waydroid.suspend)"
attach /system/bin/logcat -d -v time -b all > /root/t10-logcat.txt 2>&1
wc -l < /root/t10-logcat.txt
awk -v s="12-04 $since" '$1" "$2 >= s' /root/t10-logcat.txt |
    grep -i -E "PowerManager|power_|wakefulness|suspend|ActivityTaskManager: START|Displayed|documentsui|wm_activity_launch" |
    grep -v -E "host-AIDL|BackendUnified|checkService2|ProcessState|queryHostService" | cut -c1-200 | head -60
