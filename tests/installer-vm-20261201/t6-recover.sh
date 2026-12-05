#!/bin/bash
# On the AOSC host as root: after t6-kill-weston.sh, click the control
# center's "打开 Android 桌面" (at X Y) and record how the session recovers:
# a new Weston, the old session stopped, Android booted again and shown.
#   t6-recover.sh X Y
set -u
cd "$(dirname "$0")"
CLICK_WAIT=20 bash click.sh "$1" "$2" v092-rec-4.png > /dev/null
bash vm.sh ssh 'p=$(pgrep -u tester -x weston); echo "weston now: $p $(tr "\0" " " < /proc/$p/cmdline 2>/dev/null)"; waydroid status | grep -E "Session|Container"'
bash vm.sh run t4-wait.sh 900
sleep 30
bash vm.sh screenshot v092-rec-5.png > /dev/null
bash vm.sh ssh 'grep -n -E "Loading module .*x11|entering sleep|Android with user|rror" /home/tester/.local/state/waydroid-desktop/session.log | tail -8; coredumpctl list --no-pager 2>/dev/null | tail -3'
