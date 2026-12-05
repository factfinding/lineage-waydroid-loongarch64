#!/bin/bash
# In the VM as root (test VM only): undo t10-hold (persist.waydroid.suspend
# back to true, the default on kernels >= 4.9), send the open application
# to the background with HOME so that no Waydroid window stays open, and
# report the properties and timeouts that decide the next suspend.
set -u
attach() { timeout -s KILL 20 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -v PATH=/system/bin:/system/xbin:/vendor/bin -- "$@"; }
attach /system/bin/setprop persist.waydroid.suspend true
attach /system/bin/input keyevent KEYCODE_HOME
sleep 3
for p in waydroid.open_windows waydroid.active_apps persist.waydroid.suspend; do echo "$p=$(attach /system/bin/getprop $p)"; done
echo "screen_off_timeout=$(attach /system/bin/settings get system screen_off_timeout)"
attach /system/bin/dumpsys power | grep -E "mUserActivityTimeoutOverrideFromWindowManager|mUserInactiveOverrideFromWindowManager|mScreenOffTimeoutSetting" | head -3
attach /system/bin/dumpsys window | grep -E "isKeyguardShowing" | head -1
date +%T
