#!/bin/bash
# On the device as root: open $1 in Chrome with berberis.background_gear_up
# set to $2 for new processes (Chrome is force-stopped first so that its app
# zygote restarts with that value), wait $3 seconds, then restore the
# previous value. Prints whether the app zygote is alive, ART's
# single-threaded abort count, Chrome's processes and saves a screenshot.
set -u
P=/var/lib/waydroid/lxc
O=/root/chrome-net-20261206
C=com.android.chrome
a() { timeout 60 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
[ "$(lxc-info -P $P -n waydroid -sH)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1
old=$(a getprop berberis.background_gear_up)
echo "background_gear_up was '$old', testing '$2'"
a setprop berberis.background_gear_up "$2"
a am force-stop $C
mark=$(a date '+%m-%d %H:%M:%S.000')
a am start -a android.intent.action.VIEW -d "$1" $C 2>&1 | tail -1
sleep "${3:-25}"
a setprop berberis.background_gear_up "$old"
echo "restored: $(a getprop berberis.background_gear_up)"
a screencap -p /data/local/tmp/chrome-ab.png && a cat /data/local/tmp/chrome-ab.png > $O/chrome-ab-$2.png
echo "Chrome processes:"
a ps -A -o PID,NAME | awk -v c=$C 'index($2, c) == 1 {print "  " $1, $2}' | cut -c1-110
a logcat -d -b main,system,crash -v threadtime -T "$mark" 2>/dev/null > $O/chrome-ab-$2.txt
echo "single-threaded aborts: $(grep -c 'Failed to reach single-threaded state' $O/chrome-ab-$2.txt)"
echo "other-thread stats lines:"
grep "Other threads' abbreviated stats" $O/chrome-ab-$2.txt | sed 's/.*stats: //' | cut -c1-60 | sort | uniq -c | head -5
echo "net errors: $(grep -cE 'net::ERR|ERR_[A-Z_]{5,}' $O/chrome-ab-$2.txt)"
