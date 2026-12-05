#!/bin/bash
# On the AOSC host as root: with Android paused, click an application tile
# at (X, Y) in the app center, then record the container state, the Waydroid
# window properties and the resumed activity, and screenshot the result.
# t9-launch.sh X Y
set -u
cd "$(dirname "$0")"
before=$(bash vm.sh ssh 'wc -l < /var/lib/waydroid/waydroid.log')
CLICK_WAIT=0 bash click.sh "$1" "$2" t9-launch-0.png >/dev/null 2>&1
for i in 1 2 3 4 5 6 7 8; do
    sleep 3
    echo "=== +$((i * 3)) s $(bash vm.sh ssh 'lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH; pgrep -fa "waydroid app launch" | cut -c1-60')" | tr '\n' ' '
    echo
done
bash vm.sh ssh 'echo "open_windows=$(waydroid shell getprop waydroid.open_windows | tr -d "\r") active_apps=$(waydroid shell getprop waydroid.active_apps | tr -d "\r")";
    waydroid shell -- dumpsys activity activities 2>/dev/null | grep -m1 topResumedActivity'
bash vm.sh ssh "tail -n +$((before + 1)) /var/lib/waydroid/waydroid.log | grep -E 'unfreeze|freeze -P'"
bash vm.sh screenshot t9-launch-1.png >/dev/null 2>&1
