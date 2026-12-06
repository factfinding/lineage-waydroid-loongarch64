#!/bin/bash
# On the device as root: open URL $1 in Chrome for $2 seconds with the given
# NAME=VALUE properties set for new processes (Chrome is force-stopped first,
# so its app zygote restarts with them), then restore every property. Prints
# the app zygote and renderer processes, zygote aborts (single-threaded and
# descriptor allowlist) and net errors, and saves a screenshot.
# Usage: device-chrome-props-ab.sh URL SECS TAG NAME=VALUE...
set -u
P=/var/lib/waydroid/lxc
O=/root/chrome-net-20261206
C=com.android.chrome
a() { timeout 60 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
[ "$(lxc-info -P $P -n waydroid -sH)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1
url=$1 secs=$2 tag=$3
shift 3
declare -A old
for kv in "$@"; do
    k=${kv%%=*}
    old[$k]=$(a getprop "$k")
    a setprop "$k" "${kv#*=}"
    echo "$k: '${old[$k]}' -> '$(a getprop "$k")'"
done
a am force-stop $C
mark=$(a date '+%m-%d %H:%M:%S.000')
a am start -a android.intent.action.VIEW -d "$url" $C 2>&1 | tail -1
sleep "$secs"
for k in "${!old[@]}"; do
    a setprop "$k" "${old[$k]}"
    echo "restored $k='$(a getprop "$k")'"
done
a screencap -p /data/local/tmp/chrome-ab.png && a cat /data/local/tmp/chrome-ab.png > $O/chrome-$tag.png
echo "Chrome processes:"
a ps -A -o PID,UID,NAME | awk -v c=$C 'index($3, c) == 1 || $3 ~ /sandboxed_process/ {print "  " $1, $2, $3}' | cut -c1-120
a logcat -d -b main,system,crash -v threadtime -T "$mark" 2>/dev/null > $O/chrome-$tag.txt
echo "single-threaded aborts: $(grep -c 'Failed to reach single-threaded state' $O/chrome-$tag.txt)"
echo "descriptor aborts:"
grep -o 'Not allowlisted.*' $O/chrome-$tag.txt | sed 's/[0-9a-f]\{64\}/<key>/' | sort | uniq -c | head -5
echo "other zygote fatal lines:"
grep -E 'chrome_zygote' $O/chrome-$tag.txt | grep -E ' F |FATAL' | grep -v 'runtime.cc:714' | cut -c1-200 | head -5
echo "net errors: $(grep -cE 'net::ERR|ERR_[A-Z_]{5,}' $O/chrome-$tag.txt)"
