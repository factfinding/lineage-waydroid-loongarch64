#!/bin/bash
# On the AOSC host as root: start a nested Weston in the test VM with
# --idle-time=IDLE, wait WAIT seconds (past the idle time, so that Weston
# enters sleep mode when IDLE > 0), click twice in its window and check it.
#   weston-repro.sh IDLE WAIT
set -u
cd "$(dirname "$0")"
idle=$1 wait=$2
bash vm.sh run t5-weston.sh start "$idle"
bash vm.sh screenshot "wtest-$idle-a.png" > /dev/null
sleep "$wait"
CLICK_WAIT=2 bash click.sh 640 400 "wtest-$idle-b.png" > /dev/null
CLICK_WAIT=3 bash click.sh 640 420 "wtest-$idle-c.png" > /dev/null
bash vm.sh run t5-weston.sh check "$idle"
