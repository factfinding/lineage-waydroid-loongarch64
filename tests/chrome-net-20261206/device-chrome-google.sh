#!/bin/bash
# On the device as root: name the processes behind the TLS handshake resets
# in the last Chrome log, then open https://www.google.com in Chrome for $1
# seconds and save the screen to chrome-google.png.
set -u
P=/var/lib/waydroid/lxc
O=/root/chrome-net-20261206
a() { timeout 60 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
[ "$(lxc-info -P $P -n waydroid -sH)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1
echo "== processes with handshake resets"
for pid in $(grep 'handshake failed' $O/chrome-log.txt | awk '{print $3}' | sort -u); do
    echo "$pid $(a cat /proc/$pid/cmdline 2>/dev/null | tr '\0' ' ' | cut -c1-80) resets=$(grep 'handshake failed' $O/chrome-log.txt | awk -v p=$pid '$3 == p' | wc -l)"
done
mark=$(a date '+%m-%d %H:%M:%S.000')
a am start -a android.intent.action.VIEW -d https://www.google.com com.android.chrome 2>&1 | tail -1
sleep "${1:-30}"
a screencap -p /data/local/tmp/chrome-google.png && a cat /data/local/tmp/chrome-google.png > $O/chrome-google.png
a logcat -d -b main,system,crash -v threadtime -T "$mark" 2>/dev/null > $O/chrome-google.txt
echo "Chrome net errors since: $(grep -cE 'net::ERR|net_error' $O/chrome-google.txt)"
grep -oE 'net::ERR_[A-Z_]+|net_error -?[0-9]+' $O/chrome-google.txt | sort | uniq -c | head -5
