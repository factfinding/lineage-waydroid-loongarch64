#!/bin/bash
# In the AOSC test VM as root: probes for a8-verify.sh. Attaches to the
# container only while it is RUNNING (never into a frozen one).
# a8-probe.sh state|boot|info|watchdog|final
a() { timeout -s KILL 30 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/sh -c "$1"; }
state() { lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH 2>/dev/null; }
running() { [ "$(state)" = RUNNING ] || { echo "container $(state)"; exit 1; }; }
case $1 in
state) state ;;
boot) running; a 'getprop sys.boot_completed' ;;
info)
    running
    a 'echo system_server=$(pidof system_server) tz=$(getprop persist.sys.timezone) host_tz=[$(getprop persist.waydroid.host_timezone)] date=$(date +%H:%M:%S%z) open_windows=$(getprop waydroid.open_windows)
       dumpsys statusbar | grep -m1 mDisabled1
       dumpsys activity activities | grep -m1 topResumedActivity
       dumpsys window | grep -m1 -E "isKeyguardShowing|mKeyguardShowing|KeyguardShowing"' ;;
watchdog)
    running
    a 'logcat -d -b system -v time | grep -E "Watchdog\(" | tail -5
       logcat -d -b events -v time | grep -E "am_anr|watchdog" | tail -5' ;;
final)
    running
    a 'echo system_server=$(pidof system_server); ls /data/system/dropbox | grep -E "anr|watchdog|crash"' ;;
esac
