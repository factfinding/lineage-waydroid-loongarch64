#!/bin/bash
# Deploy library dadb8988 (Berberis 40fba234: overlay source identity,
# berberis.overlay_identity default on; b0aabc7c: version 2 AOT compile
# budget; f8766bbc: profile-selected AOT units) and persist
# berberis.aot_function_units=1 and berberis.aot_profile_units=1. Runs on the
# dev box (user-approved 2026-11-21).
cd ~/aosp-la64
L=lineage-waydroid-loongarch64/tests/deploy-20261121
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
LIB=logs/deploy-20261121/libberberis_arm64.so
mkdir -p logs/deploy-20261121
cp lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so $LIB
want=$(sha256sum $LIB | cut -c1-64)
echo "library $want"
case $want in dadb8988*) ;; *) echo "unexpected library"; exit 1 ;; esac
for attempt in 1 2 3; do
    scp -q -o ServerAliveInterval=15 $LIB la64-root:/home/noctis/libberberis_arm64-candidate.so
    have=$($SSH la64-root "sha256sum /home/noctis/libberberis_arm64-candidate.so" | cut -c1-64)
    [ "$have" = "$want" ] && break
    echo "transfer mismatch (attempt $attempt): $have"
    [ $attempt = 3 ] && exit 1
    sleep 5
done
scp -q $L/persist-aot-v2.py la64-root:/root/persist-aot-v2.py
echo "foreground before: $($SSH la64-root "timeout 10 $LXC /system/bin/sh -c 'dumpsys activity activities | grep -m1 topResumedActivity'" 2>/dev/null)"
SESSION_ENV="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
$SSH la64-device "env $SESSION_ENV waydroid session stop; sleep 3; waydroid status | head -1"
$SSH la64-root "bash -s" < $L/deploy-root-aot-v2.sh
$SSH la64-device "nohup env $SESSION_ENV waydroid session start > /home/noctis/waydroid-session.log 2>&1 < /dev/null &"
start=$(date +%s)
for i in $(seq 1 60); do
    sleep 5
    v=$($SSH la64-root "timeout 10 $LXC /system/bin/getprop sys.boot_completed" 2>/dev/null)
    [ "$v" = "1" ] && { echo "boot_completed after $(( $(date +%s) - start )) s"; break; }
done
$SSH la64-root "$LXC /system/bin/sh -c 'for p in \$(pidof zygote64 system_server); do grep -m1 libberberis_arm64 /proc/\$p/maps; done' | head -2"
for p in aot_function_units aot_profile_units overlay_identity background_gear_up unified_native code_cache_disk_mb; do
    echo "berberis.$p=[$($SSH la64-root "$LXC /system/bin/getprop berberis.$p")]"
done
sleep 20
echo "berberis_aot: $($SSH la64-root "$LXC /system/bin/pidof berberis_aot")"
$SSH la64-root "$LXC /system/bin/logcat -b crash -d | head -20"
echo done
