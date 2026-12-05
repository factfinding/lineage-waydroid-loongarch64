#!/bin/bash
# In the VM as root: PowerManagerService's state (wakefulness, timeouts,
# user activity and wake times against the current uptime), the display
# power state and the keyguard, and the Waydroid window properties.
set -u
attach() { timeout -s KILL 20 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -v PATH=/system/bin:/system/xbin:/vendor/bin -- "$@"; }
lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH
attach /system/bin/cat /proc/uptime
attach /system/bin/dumpsys power | grep -E "mWakefulness=|mWakefulnessChanging|mLastUserActivityTime|mLastWakeTime|mLastSleepTime|mUserActivitySummary|mWakeLockSummary|mScreenOffTimeoutSetting|mBootCompleted|mSystemReady|mDisplayReady|mHoldingDisplaySuspendBlocker|mUserInactiveOverride|Display Power: state|groupId=|mIsPowered|mPlugType|mBatteryLevel=|mStayOn" | head -30
attach /system/bin/dumpsys window | grep -E "mDreamingLockscreen|mShowingDream|isKeyguardShowing|mScreenOn|mAwake|interactiveState|mKeyguardShowing" | head
for p in waydroid.open_windows waydroid.active_apps persist.waydroid.suspend; do echo "$p=$(attach /system/bin/getprop $p)"; done
attach /system/bin/dumpsys activity activities | grep -E "topResumedActivity|mSleeping|isSleeping|mKeyguard" | head -5
