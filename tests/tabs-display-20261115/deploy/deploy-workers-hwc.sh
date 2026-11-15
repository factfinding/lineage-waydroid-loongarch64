#!/bin/bash
# Deploy library 44d466ef (Berberis 48014f5f, parallel AOT compilers) and
# hwcomposer c44bde52 (no non-dma-buf submissions; inode-checked buffer cache),
# user-approved 2026-11-15. Runs on the dev box from ~/aosp-la64.
cd ~/aosp-la64
L=logs/hwc-fd-20261115
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
LIB=logs/aot-control-20261115/out/libberberis_arm64.so
HWC=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/vendor/lib64/hw/hwcomposer.waydroid.so
lib_want=$(sha256sum $LIB | cut -c1-64); hwc_want=$(sha256sum $HWC | cut -c1-64)
echo "library $lib_want"; echo "hwcomposer $hwc_want"
case $lib_want in 44d466ef*) ;; *) echo "unexpected library"; exit 1 ;; esac
case $hwc_want in c44bde52*) ;; *) echo "unexpected hwcomposer"; exit 1 ;; esac
cp $HWC $L/hwcomposer.waydroid.so.fixed
for attempt in 1 2 3; do
    scp -q -o ServerAliveInterval=15 $LIB la64-device:/home/noctis/libberberis_arm64-candidate.so
    scp -q -o ServerAliveInterval=15 $HWC la64-device:/home/noctis/hwcomposer.waydroid-candidate.so
    have=$($SSH la64-device "sha256sum /home/noctis/libberberis_arm64-candidate.so /home/noctis/hwcomposer.waydroid-candidate.so" | cut -c1-64 | tr '\n' ' ')
    [ "$have" = "$lib_want $hwc_want " ] && break
    echo "transfer mismatch (attempt $attempt): $have"
    [ $attempt = 3 ] && exit 1
    sleep 5
done
SESSION_ENV="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
$SSH la64-device "env $SESSION_ENV waydroid session stop; sleep 3; waydroid status | head -1"
$SSH la64-root "bash -s" < $L/deploy-root-hwc.sh
$SSH la64-device "nohup env $SESSION_ENV waydroid session start > /home/noctis/waydroid-session.log 2>&1 < /dev/null &"
start=$(date +%s)
for i in $(seq 1 60); do
    sleep 5
    v=$($SSH la64-root "timeout 10 $LXC /system/bin/getprop sys.boot_completed" 2>/dev/null)
    [ "$v" = "1" ] && { echo "boot_completed after $(( $(date +%s) - start )) s"; break; }
done
$SSH la64-root "$LXC /system/bin/sh -c 'for p in \$(pidof zygote64 system_server); do grep -m1 libberberis_arm64 /proc/\$p/maps; done' | head -2"
$SSH la64-root "$LXC /system/bin/sh -c 'p=\$(pidof android.hardware.graphics.composer@2.1-service); grep -m1 hwcomposer.waydroid /proc/\$p/maps; echo composer \$p'"
sleep 30
$SSH la64-root "$LXC /system/bin/sh -c 'echo composer still \$(pidof android.hardware.graphics.composer@2.1-service)'"
$SSH la64-root "$LXC /system/bin/logcat -b crash -d | head -20"
$SSH la64-root "$LXC /system/bin/logcat -d | grep -E 'not a dma-buf|failed to create a wayland buffer|hwcomposer' | tail -5"
$SSH la64-root "timeout 120 $LXC /system/bin/berberis_aot ctl status" | python3 -c "import json,sys; d=json.load(sys.stdin); a=d['aot']; print('mode', a['mode'], 'workers', a.get('workers'), 'max', a.get('max_workers'), 'running', len(a.get('running', [])), 'queue', a['queue'])"
echo done
