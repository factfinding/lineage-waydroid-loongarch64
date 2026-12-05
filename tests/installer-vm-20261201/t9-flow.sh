#!/bin/bash
# On the AOSC host as root: click 启动 Android at (X, Y), wait for Android's
# boot, then sample the container state and waydroid.open_windows until
# Waydroid freezes it (no Android window) or $3 seconds pass (default 400).
# t9-flow.sh X Y [LIMIT]
set -u
cd "$(dirname "$0")"
CLICK_WAIT=5 bash click.sh "$1" "$2" t9-flow-0.png >/dev/null 2>&1
start=$(date +%s)
bash vm.sh ssh 'for i in $(seq 90); do
    [ "$(timeout 5 waydroid shell getprop sys.boot_completed 2>/dev/null | tr -d "\r")" = 1 ] && break
    sleep 10
done; echo "boot after ~$((i * 10)) s"; waydroid status | head -2'
limit=${3:-400}
bash vm.sh ssh "for t in \$(seq 0 10 $limit); do
    s=\$(lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH); w=-
    [ \"\$s\" = RUNNING ] && w=\$(timeout 5 waydroid shell getprop waydroid.open_windows | tr -d '\r')/\$(timeout 5 waydroid shell getprop waydroid.active_apps | tr -d '\r')
    echo \"\$(date +%T) \$s open_windows/active_apps=\$w\"
    [ \"\$s\" = FROZEN ] && break
    sleep 10
done"
bash vm.sh screenshot t9-flow-1.png >/dev/null 2>&1
