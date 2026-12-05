#!/bin/bash
# On the dev box: in the AOSC test VM (Plasma X11, nested Weston) with the
# frozen-time / host time zone pair over existing data: starts Android from
# the control center (启动 Android at 372,445), records the state at
# boot_completed, waits until Android pauses (frozen) and keeps it paused for
# HOLD seconds, then takes a screenshot. Opening an application is done by
# hand afterwards (the app center layout differs while paused).
# a8-verify.sh NAME [HOLD=300]
set -u
name=$1 hold=${2:-300}
vm=/data/libvirt/install/aosc-desktop-test
here=$(dirname "$0")
p() { ssh la64-root "cd $vm && bash vm.sh ssh bash /root/a8-probe.sh $1" 2>/dev/null | tr -d '\r'; }
scp -q "$here/a8-probe.sh" "la64-root:$vm/" && ssh la64-root "cd $vm && bash vm.sh put $vm/a8-probe.sh /root/a8-probe.sh"
start=$(date +%s)
t() { echo "[$(date +%T) +$(($(date +%s) - start))s] $*"; }
bash "$here/a8-click.sh" 372 445 "$name-start" 3 > /dev/null
t "clicked 启动 Android"
while [ $(($(date +%s) - start)) -lt 900 ]; do
    [ "$(p boot)" = 1 ] && break
    sleep 15
done
t "boot_completed=$(p boot)"
p info
bash "$here/a8-click.sh" - - "$name-boot" > /dev/null
paused=""
while [ $(($(date +%s) - start)) -lt 1500 ]; do
    [ "$(p state)" = FROZEN ] && { paused=1; break; }
    sleep 10
done
[ -n "$paused" ] || { t "not paused: $(p state)"; p info; exit 1; }
t "container FROZEN"
sleep "$hold"
t "held $hold s, state $(p state)"
bash "$here/a8-click.sh" 110 263 "$name-paused" 5 > /dev/null
t "app center shown"
