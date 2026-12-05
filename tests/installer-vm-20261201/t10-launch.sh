#!/bin/bash
# On the AOSC host as root: with Android paused, click an application tile
# at (X, Y) in the app center; for 90 s sample the container state and the
# Waydroid window properties; while Android runs, record the battery that
# the health HAL reports and the resumed activity; then show the nested
# Weston window (taskbar entry at WX, WY) and screenshot it.
# t10-launch.sh X Y WX WY
set -u
cd "$(dirname "$0")"
before=$(bash vm.sh ssh 'wc -l < /var/lib/waydroid/waydroid.log')
CLICK_WAIT=0 bash click.sh "$1" "$2" t10-launch-0.png >/dev/null 2>&1
battery=""
for i in $(seq 18); do
    sleep 5
    line=$(bash vm.sh ssh 's=$(lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH); w=-
        [ "$s" = RUNNING ] && w=$(timeout 5 waydroid shell getprop waydroid.open_windows | tr -d "\r")/$(timeout 5 waydroid shell getprop waydroid.active_apps | tr -d "\r")
        echo "$(date +%T) $s $w"')
    echo "+$((i * 5)) s $line"
    if [ -z "$battery" ] && [ "${line#* RUNNING}" != "$line" ]; then
        battery=$(bash vm.sh ssh 'timeout 10 waydroid shell -- dumpsys battery 2>/dev/null | grep -E "AC powered|present|status|health|level|temperature" | tr -s " " | tr "\n" ";"')
        echo "battery: $battery"
    fi
done
bash vm.sh ssh 'timeout 10 waydroid shell -- dumpsys activity activities 2>/dev/null | grep -m1 topResumedActivity; timeout 5 waydroid shell -- pidof android.hardware.health-service.waydroid android.hardware.health-service.example'
bash vm.sh ssh "tail -n +$((before + 1)) /var/lib/waydroid/waydroid.log | grep -E 'unfreeze|freeze -P'"
bash vm.sh screenshot t10-launch-1.png >/dev/null 2>&1
CLICK_WAIT=2 bash click.sh "$3" "$4" t10-launch-2.png >/dev/null 2>&1
