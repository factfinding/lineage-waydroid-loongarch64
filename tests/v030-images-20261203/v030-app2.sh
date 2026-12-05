#!/bin/bash
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
pkg=com.primatelabs.parkdale
$LXC /system/bin/logcat -c
$LXC /system/bin/cmd package resolve-activity --brief -c android.intent.category.LAUNCHER $pkg | tail -1
act=$($LXC /system/bin/cmd package resolve-activity --brief -c android.intent.category.LAUNCHER $pkg | tail -1)
$LXC /system/bin/am start -W -n "$act" 2>&1 | head -8
sleep 15
pid=$($LXC /system/bin/pidof $pkg); echo "pid=$pid"
[ -n "$pid" ] && echo "maps libberberis: $($LXC /system/bin/grep -c libberberis_arm64 /proc/$pid/maps), guest arm64 libs: $($LXC /system/bin/grep -c '/lib/arm64/' /proc/$pid/maps)"
$LXC /system/bin/logcat -d | grep -E "ActivityTaskManager|ActivityManager: (Start proc|Process|Killing)|$pkg|AndroidRuntime|DEBUG" | grep -v "Accessing hidden" | head -25
echo "--- crash"; $LXC /system/bin/logcat -b crash -d | head -10
