#!/bin/sh
# On the device host as root: stop the capture of profiling-start.sh by PID
# (the shell and its children only) and clear the live property.
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
shell=$(cat /root/genshin-startup-capture.pid 2>/dev/null)
if [ -n "$shell" ]; then
    children=$(ps -o pid= --ppid "$shell")
    for c in $children; do kill $(ps -o pid= --ppid "$c") $c 2>/dev/null; done
    kill "$shell" 2>/dev/null
fi
$LXC /system/bin/setprop berberis.profiling ''
echo "berberis.profiling=[$($LXC /system/bin/getprop berberis.profiling)]"
wc -l /root/genshin-startup-logcat.txt
