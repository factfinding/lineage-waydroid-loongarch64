#!/bin/bash
# Deploy library 23986649 (Berberis 89db3bb4: cpuinfo/HWCAP unification and
# RDM/FP16 fixes 35bccfd7, fast_nan 125878d6, native_fp_step + fast_estimate
# 89db3bb4), persist berberis.native_fp_step, install waydroid-desktop 0.6.0
# (29250b3). User-approved 2026-11-17. Runs on the dev box.
cd ~/aosp-la64
L=logs/fp-estimate-20261117
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
LIB=$L/libberberis_arm64.so
DEB=waydroid-desktop/dist/waydroid-desktop_0.6.0_aosc_loongarch64.deb
cp lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so $LIB
want=$(sha256sum $LIB | cut -c1-64)
echo "library $want"
case $want in 23986649*) ;; *) echo "unexpected library"; exit 1 ;; esac
for attempt in 1 2 3; do
    scp -q -o ServerAliveInterval=15 $LIB la64-device:/home/noctis/libberberis_arm64-candidate.so
    scp -q -o ServerAliveInterval=15 $DEB la64-device:/home/noctis/waydroid-desktop_0.6.0_aosc_loongarch64.deb
    have=$($SSH la64-device "sha256sum /home/noctis/libberberis_arm64-candidate.so" | cut -c1-64)
    [ "$have" = "$want" ] && break
    echo "transfer mismatch (attempt $attempt): $have"
    [ $attempt = 3 ] && exit 1
    sleep 5
done
scp -q $L/persist-step.py la64-root:/root/persist-step.py
echo "foreground before: $($SSH la64-root "timeout 10 $LXC /system/bin/sh -c 'dumpsys activity activities | grep -m1 topResumedActivity'" 2>/dev/null)"
SESSION_ENV="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
$SSH la64-device "env $SESSION_ENV waydroid session stop; sleep 3; waydroid status | head -1"
$SSH la64-root "bash -s" < $L/deploy-root.sh
$SSH la64-device "nohup env $SESSION_ENV waydroid session start > /home/noctis/waydroid-session.log 2>&1 < /dev/null &"
start=$(date +%s)
for i in $(seq 1 60); do
    sleep 5
    v=$($SSH la64-root "timeout 10 $LXC /system/bin/getprop sys.boot_completed" 2>/dev/null)
    [ "$v" = "1" ] && { echo "boot_completed after $(( $(date +%s) - start )) s"; break; }
done
$SSH la64-root "$LXC /system/bin/sh -c 'for p in \$(pidof zygote64 system_server); do grep -m1 libberberis_arm64 /proc/\$p/maps; done' | head -2"
for p in native_fp_step fast_estimate fast_nan fz_ignore native_fp; do
    echo "berberis.$p=[$($SSH la64-root "$LXC /system/bin/getprop berberis.$p")]"
done
echo "(empty fast_estimate/fast_nan/fz_ignore = default on)"
sleep 20
$SSH la64-root "$LXC /system/bin/logcat -b crash -d | head -20"
$SSH la64-root "bash -s" < $L/install-desktop.sh
echo done
