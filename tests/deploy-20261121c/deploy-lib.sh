#!/bin/bash
# Library-only deploy of the current build (switches unchanged): checks the
# library hash prefix given as $1, stops the session as noctis, backs up and
# replaces the library overlay, restarts and checks. $2 names the backup.
# Runs on the dev box (user-approved deploys only).
cd ~/aosp-la64
L=lineage-waydroid-loongarch64/tests/deploy-20261121c
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
mkdir -p logs/deploy-20261121c
LIB=logs/deploy-20261121c/libberberis_arm64.so
cp lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so $LIB
want=$(sha256sum $LIB | cut -c1-64)
echo "library $want"
case $want in $1*) ;; *) echo "unexpected library (want $1)"; exit 1 ;; esac
for attempt in 1 2 3; do
    scp -q -o ServerAliveInterval=15 $LIB la64-root:/home/noctis/libberberis_arm64-candidate.so
    have=$($SSH la64-root "sha256sum /home/noctis/libberberis_arm64-candidate.so" | cut -c1-64)
    [ "$have" = "$want" ] && break
    echo "transfer mismatch (attempt $attempt): $have"
    [ $attempt = 3 ] && exit 1
    sleep 5
done
echo "foreground before: $($SSH la64-root "timeout 10 $LXC /system/bin/sh -c 'dumpsys activity activities | grep -m1 topResumedActivity'" 2>/dev/null)"
SESSION_ENV="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
$SSH la64-device "env $SESSION_ENV waydroid session stop; sleep 3; waydroid status | head -1"
sed "s/-aot-fixes/-$2/" lineage-waydroid-loongarch64/tests/deploy-20261121b/deploy-root-fixes.sh |
    $SSH la64-root "bash -s"
$SSH la64-device "nohup env $SESSION_ENV waydroid session start > /home/noctis/waydroid-session.log 2>&1 < /dev/null &"
start=$(date +%s)
for i in $(seq 1 60); do
    sleep 5
    v=$($SSH la64-root "timeout 10 $LXC /system/bin/getprop sys.boot_completed" 2>/dev/null)
    [ "$v" = "1" ] && { echo "boot_completed after $(( $(date +%s) - start )) s"; break; }
done
echo "container library: $($SSH la64-root "$LXC /system/bin/sha256sum /system/lib64/libberberis_arm64.so" | cut -c1-16)"
for p in aot_function_units aot_profile_units background_gear_up unified_native; do
    echo "berberis.$p=[$($SSH la64-root "$LXC /system/bin/getprop berberis.$p")]"
done
sleep 20
echo "berberis_aot: $($SSH la64-root "$LXC /system/bin/pidof berberis_aot")"
$SSH la64-root "$LXC /system/bin/logcat -b crash -d | head -20"
echo done
