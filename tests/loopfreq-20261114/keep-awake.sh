#!/bin/bash
# Keeps the Waydroid display awake (suspend_action = freeze would freeze the
# whole container on screen-off) until round two prints "done". Sends the
# same KEYCODE_WAKEUP the bench sends before every case; changes no setting.
cd ~/aosp-la64
L=logs/loopfreq-20261114
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
while ! grep -q "^done" $L/round2.out 2>/dev/null; do
    ssh la64-root "timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP" > /dev/null 2>&1
    sleep 60
done
