#!/bin/bash
# On the AOSC host as root: with desktop 0.9.2 on an X11 desktop, start
# Android from the control center's "启动 Android" (at X Y), wait for boot,
# let more than Weston's default 300 s idle time pass, then click twice in
# the nested Weston window and check that Weston still runs.
#   t6-idle.sh X Y
set -u
cd "$(dirname "$0")"
x=$1 y=$2
start=$(date +%s)
CLICK_WAIT=15 bash click.sh "$x" "$y" v092-idle-1.png > /dev/null
bash vm.sh run t4-wait.sh 900
while [ $(( $(date +%s) - start )) -lt 400 ]; do sleep 10; done
echo "== $(( $(date +%s) - start )) s after the click"
bash vm.sh ssh 'p=$(pgrep -u tester -x weston); echo "weston $p: $(tr "\0" " " < /proc/$p/cmdline)"; echo "sleep lines: $(grep -c "entering sleep mode" /home/tester/.local/state/waydroid-desktop/session.log)"'
bash vm.sh screenshot v092-idle-2.png > /dev/null
CLICK_WAIT=2 bash click.sh 640 400 v092-idle-3.png > /dev/null
CLICK_WAIT=5 bash click.sh 660 420 v092-idle-4.png > /dev/null
bash vm.sh ssh 'echo "weston after clicks: $(pgrep -u tester -x weston)"; coredumpctl list --no-pager 2>/dev/null | tail -2; waydroid status | head -2'
