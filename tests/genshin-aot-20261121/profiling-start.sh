#!/bin/sh
# On the device host as root: turn on Berberis compile statistics for Genshin
# (live property only, gone at the next container start) and capture them
# from logcat into /root/genshin-startup-logcat.txt. Stop with
# profiling-stop.sh, which kills the capture by its recorded PID.
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
$LXC /system/bin/setprop berberis.profiling com.miHoYo.ys.bilibili
echo "berberis.profiling=[$($LXC /system/bin/getprop berberis.profiling)]"
: > /root/genshin-startup-logcat.txt
nohup sh -c "$LXC /system/bin/logcat -v threadtime -T 1 | grep --line-buffered -E 'berberis-la64: (compile-|persistent-preinstall|gear-up)' >> /root/genshin-startup-logcat.txt" \
    > /dev/null 2>&1 &
echo $! > /root/genshin-startup-capture.pid
sleep 1
echo "capture shell $(cat /root/genshin-startup-capture.pid): $(ps -o pid,args --ppid $(cat /root/genshin-startup-capture.pid) | tail -n +2 | cut -c1-80 | tr '\n' ';')"
date
