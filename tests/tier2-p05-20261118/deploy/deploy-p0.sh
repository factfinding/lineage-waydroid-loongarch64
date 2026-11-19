#!/bin/bash
# Deploy library 4a7506e4 (Berberis fb187e39: second-tier P0 statistics,
# berberis.wide_hot_regions (off), comma-separated berberis.profiling, on
# top of a0b36c40's four conversion switches), persist the conversion
# switches, then enable P0 diagnostics for Genshin and Bilibili (live
# property only) and capture their compile statistics. User-approved
# 2026-11-19. Runs on the dev box.
cd ~/aosp-la64
L=logs/tier2-p0app-20261119
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
LIB=$L/libberberis_arm64.so
PROFILE=com.miHoYo.ys.bilibili,tv.danmaku.bili
cp lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so $LIB
want=$(sha256sum $LIB | cut -c1-64)
echo "library $want"
case $want in 4a7506e4*) ;; *) echo "unexpected library"; exit 1 ;; esac
for attempt in 1 2 3; do
    scp -q -o ServerAliveInterval=15 $LIB la64-device:/home/noctis/libberberis_arm64-candidate.so
    have=$($SSH la64-device "sha256sum /home/noctis/libberberis_arm64-candidate.so" | cut -c1-64)
    [ "$have" = "$want" ] && break
    echo "transfer mismatch (attempt $attempt): $have"
    [ $attempt = 3 ] && exit 1
    sleep 5
done
scp -q $L/persist-conv.py la64-root:/root/persist-conv.py
echo "foreground before: $($SSH la64-root "timeout 10 $LXC /system/bin/sh -c 'dumpsys activity activities | grep -m1 topResumedActivity'" 2>/dev/null)"
SESSION_ENV="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
$SSH la64-device "env $SESSION_ENV waydroid session stop; sleep 3; waydroid status | head -1"
$SSH la64-root "bash -s" < $L/deploy-root-p0.sh
$SSH la64-device "nohup env $SESSION_ENV waydroid session start > /home/noctis/waydroid-session.log 2>&1 < /dev/null &"
start=$(date +%s)
for i in $(seq 1 60); do
    sleep 5
    v=$($SSH la64-root "timeout 10 $LXC /system/bin/getprop sys.boot_completed" 2>/dev/null)
    [ "$v" = "1" ] && { echo "boot_completed after $(( $(date +%s) - start )) s"; break; }
done
$SSH la64-root "$LXC /system/bin/sh -c 'for p in \$(pidof zygote64 system_server); do grep -m1 libberberis_arm64 /proc/\$p/maps; done' | head -2"
for p in native_fp_round native_fp_fixed native_ucvtf64 native_fp_vconvert native_fp_step wide_hot_regions; do
    echo "berberis.$p=[$($SSH la64-root "$LXC /system/bin/getprop berberis.$p")]"
done
sleep 20
$SSH la64-root "$LXC /system/bin/logcat -b crash -d | head -20"
# P0 diagnostics: a live property, gone at the next container start.
$SSH la64-root "$LXC /system/bin/setprop berberis.profiling $PROFILE; $LXC /system/bin/getprop berberis.profiling"
# Keep every compile statistics line of the session in a host file.
$SSH la64-root "nohup setsid bash -c '$LXC /system/bin/logcat -v threadtime | grep --line-buffered -E \"compile-(hist|stats)|gear-up #|persistent-hit #\" >> /root/p0app-logcat.txt' > /dev/null 2>&1 < /dev/null & sleep 1; pgrep -f 'logcat -v threadtime' | head -3"
echo done
