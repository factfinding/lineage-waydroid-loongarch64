#!/bin/bash
# Deploy library LIB_SHA (Berberis HEAD: 4e366e86 far runtime operations,
# 8acb3807 PreserveRegister index, a0bbe057 profile_waiting, and the exit()
# teardown fix) and waydroid-desktop 0.6.1 (da095a6). Switches unchanged.
# Runs on the dev box (user-approved 2026-11-21).
cd ~/aosp-la64
L=lineage-waydroid-loongarch64/tests/deploy-20261121b
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
LIB=logs/deploy-20261121b/libberberis_arm64.so
DEB=waydroid-desktop/dist/waydroid-desktop_0.6.1_aosc_loongarch64.deb
mkdir -p logs/deploy-20261121b
cp lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so $LIB
want=$(sha256sum $LIB | cut -c1-64)
echo "library $want"
case $want in $1*) ;; *) echo "unexpected library (want $1)"; exit 1 ;; esac
echo "desktop $(sha256sum $DEB | cut -c1-64)"
for attempt in 1 2 3; do
    scp -q -o ServerAliveInterval=15 $LIB la64-root:/home/noctis/libberberis_arm64-candidate.so
    have=$($SSH la64-root "sha256sum /home/noctis/libberberis_arm64-candidate.so" | cut -c1-64)
    [ "$have" = "$want" ] && break
    echo "transfer mismatch (attempt $attempt): $have"
    [ $attempt = 3 ] && exit 1
    sleep 5
done
scp -q $DEB la64-root:/home/noctis/waydroid-desktop_0.6.1_aosc_loongarch64.deb
echo "foreground before: $($SSH la64-root "timeout 10 $LXC /system/bin/sh -c 'dumpsys activity activities | grep -m1 topResumedActivity'" 2>/dev/null)"
SESSION_ENV="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
$SSH la64-device "env $SESSION_ENV waydroid session stop; sleep 3; waydroid status | head -1"
$SSH la64-root "bash -s" < $L/deploy-root-fixes.sh
$SSH la64-device "nohup env $SESSION_ENV waydroid session start > /home/noctis/waydroid-session.log 2>&1 < /dev/null &"
start=$(date +%s)
for i in $(seq 1 60); do
    sleep 5
    v=$($SSH la64-root "timeout 10 $LXC /system/bin/getprop sys.boot_completed" 2>/dev/null)
    [ "$v" = "1" ] && { echo "boot_completed after $(( $(date +%s) - start )) s"; break; }
done
echo "container library: $($SSH la64-root "$LXC /system/bin/sha256sum /system/lib64/libberberis_arm64.so" | cut -c1-16)"
for p in aot_function_units aot_profile_units overlay_identity background_gear_up unified_native; do
    echo "berberis.$p=[$($SSH la64-root "$LXC /system/bin/getprop berberis.$p")]"
done
$SSH la64-root "apt-get install -y /home/noctis/waydroid-desktop_0.6.1_aosc_loongarch64.deb > /root/waydroid-desktop-install-061.log 2>&1; echo apt=\$?; tail -4 /root/waydroid-desktop-install-061.log; dpkg -s waydroid-desktop | grep -E '^(Status|Version)'"
sleep 20
echo "berberis_aot: $($SSH la64-root "$LXC /system/bin/pidof berberis_aot")"
$SSH la64-root "$LXC /system/bin/logcat -b crash -d | head -20"
echo done
