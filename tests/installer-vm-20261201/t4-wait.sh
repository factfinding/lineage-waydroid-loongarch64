#!/bin/bash
# In the VM as root: after the control center's "启动 Android", wait up to
# $1 seconds (default 900) for sys.boot_completed, then print the build,
# the Berberis property count, the session state and the crash buffer.
set -u
limit=${1:-900}
start=$(date +%s)
while :; do
    done_flag=$(waydroid shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')
    [ "$done_flag" = 1 ] && break
    [ $(( $(date +%s) - start )) -ge "$limit" ] && break
    sleep 10
done
echo "boot_completed=${done_flag:-} after $(( $(date +%s) - start )) s of waiting"
waydroid status 2>&1 | head -4
echo "incremental $(waydroid shell getprop ro.build.version.incremental 2>/dev/null | tr -d '\r')"
echo "berberis props $(waydroid shell getprop 2>/dev/null | grep -c '^\[berberis\.')"
echo "abilist $(waydroid shell getprop ro.product.cpu.abilist 2>/dev/null | tr -d '\r')"
echo "native bridge $(waydroid shell getprop ro.dalvik.vm.native.bridge 2>/dev/null | tr -d '\r')"
echo "uptime $(waydroid shell cat /proc/uptime 2>/dev/null | cut -d' ' -f1)"
echo "--- crash buffer"
waydroid shell -- logcat -b crash -d 2>/dev/null | head -20
echo "--- top activity"
waydroid shell -- dumpsys activity activities 2>/dev/null | grep -m1 topResumedActivity
