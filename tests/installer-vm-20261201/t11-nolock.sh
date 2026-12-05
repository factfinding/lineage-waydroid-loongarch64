#!/bin/bash
# In the VM as root (test VM only): check whether the swipe keyguard is what
# keeps host-launched applications paused ("sleep"). Turn the keyguard off
# the way ro.lockscreen.disable.default would (LockSettings
# lockscreen.disabled), dismiss it, wake the display, and report the
# keyguard, wakefulness and activity sleep state before and after.
set -u
attach() { timeout -s KILL 20 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -v PATH=/system/bin:/system/xbin:/vendor/bin -- "$@"; }
state() {
    echo "container $(lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH)"
    attach /system/bin/dumpsys power | grep -E "mWakefulness=|Display Power: state" | head -3
    attach /system/bin/dumpsys window | grep -E "isKeyguardShowing|mDreamingLockscreen|mAwake" | head -4
    attach /system/bin/dumpsys activity activities | grep -E "topResumedActivity|isSleeping" | head -4
    for p in waydroid.open_windows waydroid.active_apps persist.waydroid.suspend; do echo "$p=$(attach /system/bin/getprop $p)"; done
}
echo "== before"; state
echo "== set-disabled: $(attach /system/bin/cmd lock_settings set-disabled true 2>&1)"
echo "get-disabled: $(attach /system/bin/cmd lock_settings get-disabled 2>&1)"
attach /system/bin/input keyevent KEYCODE_WAKEUP
attach /system/bin/wm dismiss-keyguard
sleep 3
echo "== after"; state
