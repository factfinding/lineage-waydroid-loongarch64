#!/bin/bash
# In the test VM as root: why the Android runtime restarted (crash buffer,
# watchdog and fatal lines between FROM and TO).
set -u
from=${1:-"12-05 13:33:00"} to=${2:-"12-05 13:35:10"}
a() { timeout -s KILL 40 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/sh -c "$*"; }
echo "== crash buffer"
a "logcat -d -b crash" | tail -60 | cut -c1-220
echo "== events"
a "logcat -d -b all" | awk -v f="$from" -v t="$to" "substr(\$0,1,14) >= f && substr(\$0,1,14) <= t" |
    grep -E "Watchdog|FATAL|Fatal|SIGSEGV|SIGABRT|signal [0-9]|died|zygote|system_server|boot_progress_start|am_crash|Exit zygote|Sending signal|lowmemory|lmkd|kill" |
    cut -c1-220 | head -60
