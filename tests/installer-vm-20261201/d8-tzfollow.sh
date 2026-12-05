#!/bin/bash
# On the dev box: in the Debian test VM with Android running, sets
# persist.waydroid.host_timezone to each ZONE in turn (as the control center
# does when the host's zone changes) and measures how long Android takes to
# follow (persist.sys.timezone and the shell's date), at most 90 s per zone.
# d8-tzfollow.sh ZONE...
set -u
g() { sh "$HOME/aosp-la64/logs/debian-loong64-vm-20261017/guest-ssh" "$@"; }
a() { g "timeout -s KILL 30 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/sh -c '$*'" 2>/dev/null | tr -d '\r'; }
t() { echo "[$(date +%T)] $*"; }
for zone in "$@"; do
    a "setprop persist.waydroid.host_timezone $zone"
    start=$(date +%s)
    t "host_timezone=$zone"
    while :; do
        now=$(a 'echo $(getprop persist.sys.timezone) $(date +%H:%M:%S%z)')
        set -- $now
        if [ "$1" = "$zone" ]; then t "followed after $(($(date +%s) - start)) s: $now"; break; fi
        if [ $(($(date +%s) - start)) -ge 90 ]; then t "NOT followed after 90 s: $now"; break; fi
        sleep 3
    done
done
a 'logcat -d -b system -v time | grep WaydroidHostTimeZone | tail -4'
