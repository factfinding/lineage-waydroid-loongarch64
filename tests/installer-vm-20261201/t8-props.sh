#!/bin/bash
# In the VM as root: the container state, the properties that decide
# whether Android suspends (freezes) the container at its screen-off
# timeout, Android's wakefulness, and the last freeze/unfreeze lines.
set -u
lxc-info -P /var/lib/waydroid/lxc -n waydroid -s
if [ "$(lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH)" = RUNNING ]; then
    for p in waydroid.open_windows waydroid.active_apps persist.waydroid.multi_windows persist.waydroid.suspend; do
        echo "$p=$(waydroid shell getprop $p | tr -d '\r')"
    done
    echo "screen_off_timeout=$(waydroid shell -- settings get system screen_off_timeout | tr -d '\r')"
    waydroid shell -- dumpsys power 2>/dev/null | grep -E "mWakefulness=|mLastUserActivityTime=|mWakeLockSummary="
    waydroid shell -- dumpsys activity activities 2>/dev/null | grep -m1 topResumedActivity
fi
date
grep -n -E "freeze|unfreeze" /var/lib/waydroid/waydroid.log | tail -3
