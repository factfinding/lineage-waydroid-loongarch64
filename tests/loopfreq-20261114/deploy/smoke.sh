#!/bin/bash
# Post-deploy smoke test (2026-11-14 17:17 deployment of d5f0529f). Waits
# until the boot/AOT peak has passed, keeps the display awake (screen-off
# freezes the container) and runs app-smoke.py on the device as root.
set -u
cd ~/aosp-la64/logs/deploy-20261114-pm
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
PKGS=com.android.chrome,com.antutu.ABenchMark,com.antutu.benchmark.full.lite,com.blizzard.wtcg.hearthstone,com.example.dav1dprobe,com.facebook.katana,com.google.android.apps.bard,com.google.android.apps.maps,com.google.android.gm,com.google.android.youtube,com.halfbrick.fruitninjafree,com.hypergryph.arknights,com.instagram.android,com.ironhidegames.android.kingdomrush,com.miHoYo.ys.bilibili,com.netease.cloudmusic,com.primatelabs.parkdale,com.rovio.baba,com.supercell.clashroyale,com.taptap,com.tencent.jkchess,com.tencent.mobileqq,com.tencent.qqmusic,com.tencent.tmgp.sgame,com.twitter.android,com.xingin.xhs
ssh la64-root "waydroid container unfreeze" > /dev/null 2>&1
# Android sleeps after screen_off_timeout without user activity
# (KEYCODE_WAKEUP is not activity) and Waydroid then freezes the container.
# stay_on_while_plugged_in has no effect: Waydroid reports no power source.
# Raise the timeout for the smoke test only and restore the original value.
TIMEOUT=$(ssh la64-root "$LXC /system/bin/settings get system screen_off_timeout")
echo "screen_off_timeout before=$TIMEOUT"
ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout 1800000"
ssh la64-root "timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP"
# The screen-off timeout is 60 s: wake every 20 s from the start, or the
# container freezes (and its load average falls, mimicking an idle device).
(while [ ! -f smoke.finished ]; do
    ssh la64-root "timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP" > /dev/null 2>&1
    sleep 20
done) &
for i in $(seq 1 60); do
    load=$(ssh la64-root "cut -d' ' -f1 /proc/loadavg")
    awk -v l="$load" 'BEGIN { exit !(l < 3.0) }' && break
    sleep 15
done
echo "start $(date +%T) load=$load"
scp -q app-smoke.py la64-root:/root/app-smoke.py
ssh la64-root "python3 /root/app-smoke.py $PKGS 25" > app-smoke.txt 2>&1
echo "smoke exit=$?"
scp -q la64-root:/root/app-smoke.json app-smoke.json
# YouTube has no LAUNCHER activity: start it through its MAIN intent.
ssh la64-root "$LXC /system/bin/am start -W -a android.intent.action.MAIN -p com.google.android.youtube 2>&1 | tail -3; sleep 15; $LXC /system/bin/pidof com.google.android.youtube; $LXC /system/bin/am force-stop com.google.android.youtube" > youtube.txt 2>&1
ssh la64-root "$LXC /system/bin/logcat -b crash -d" > crash-buffer.txt 2>&1
touch smoke.finished
ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout $TIMEOUT"
echo "screen_off_timeout restored=$(ssh la64-root "$LXC /system/bin/settings get system screen_off_timeout")"
echo "done $(date +%T)"
