#!/bin/bash
# On the device as root: open $1 in Chrome (com.android.chrome), wait $2
# seconds, save the screen to $O/chrome-open.png and print Chrome's log lines
# (crashes, net errors, Berberis signals) since the start.
set -u
P=/var/lib/waydroid/lxc
O=/root/chrome-net-20261206
C=com.android.chrome
a() { timeout 60 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
[ "$(lxc-info -P $P -n waydroid -sH)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1
mark=$(a date '+%m-%d %H:%M:%S.000')
a am start -a android.intent.action.VIEW -d "$1" $C 2>&1 | tail -2
sleep ${2:-25}
a screencap -p /data/local/tmp/chrome-open.png && a cat /data/local/tmp/chrome-open.png > $O/chrome-open.png
echo "Chrome processes: $(a ps -A -o PID,NAME | awk -v c=$C 'index($2, c) == 1 || index($2, "com.google.android.webview") == 1 {printf "%s=%s ", $1, $2}')"
a logcat -d -b main,system,crash,events -v threadtime -T "$mark" 2>/dev/null > $O/chrome-log.txt
pids=" $(a ps -A -o PID,NAME | awk -v c=$C 'index($2, c) == 1 {print $1}' | tr '\n' ' ') "
echo "== crash / death / net error lines"
grep -E 'am_crash|am_proc_died.*chrome|am_anr|FATAL|F DEBUG|Fatal signal|net::ERR|ERR_[A-Z_]{5,}|cr_.*(Error|Exception)|SIGSEGV|SIGILL|SIGBUS|SIGTRAP|chromium.*(ERROR|FATAL)' $O/chrome-log.txt |
    cut -c1-230 | head -30
echo "== Chrome process lines by tag (top 25)"
awk -v p="$pids" 'index(p, " " $3 " ")' $O/chrome-log.txt | awk '{print $5, $6}' | sort | uniq -c | sort -rn | head -25
