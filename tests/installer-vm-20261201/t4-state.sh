#!/bin/bash
# In the VM as root: session, container and desktop processes, the session
# log, the desktop unit's journal and the Android crash buffer. $1 is the
# desktop user (default tester). `waydroid shell --` keeps options such as
# -d away from waydroid's own parser.
set -u
user=${1:-tester}
date
waydroid status 2>&1 | head -3
lxc-info -P /var/lib/waydroid/lxc -n waydroid 2>&1 | head -3
echo "--- processes"
ps -eo pid,user,etime,args | grep -E '[w]eston|[w]aydroid|[e]lectron --software' | cut -c1-160
echo "--- session log"
tail -25 /home/$user/.local/state/waydroid-desktop/session.log 2>/dev/null
echo "--- desktop unit journal"
uid=$(id -u "$user")
journalctl _UID=$uid --since "-15 min" --no-pager 2>/dev/null | grep -vE 'kwin_x11|plasmashell.*qml' | tail -30
echo "--- crash buffer"
timeout 60 waydroid shell -- logcat -b crash -d 2>&1 | tr -d '\r' | head -30
echo "--- top activity"
timeout 60 waydroid shell -- dumpsys activity activities 2>/dev/null | tr -d '\r' | grep -m2 -E 'topResumedActivity|mResumedActivity'
