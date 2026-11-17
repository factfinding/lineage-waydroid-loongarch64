#!/bin/bash
# Deploy library 0402c206 (Berberis ca895413: AOT lookup cache 1f3293ff, FZ
# guard sharing 46c6ddad (switch off), fz_ignore default on) and
# waydroid-desktop 0.4.0 (2e85400), user-approved 2026-11-17. Dev box.
cd ~/aosp-la64
L=logs/fz-ignore-20261117
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
LIB=$L/libberberis_arm64.so
DEB=waydroid-desktop/dist/waydroid-desktop_0.4.0_aosc_loongarch64.deb
cp lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so $LIB
want=$(sha256sum $LIB | cut -c1-64)
echo "library $want"
case $want in 0402c206*) ;; *) echo "unexpected library"; exit 1 ;; esac
for attempt in 1 2 3; do
    scp -q -o ServerAliveInterval=15 $LIB la64-device:/home/noctis/libberberis_arm64-candidate.so
    scp -q -o ServerAliveInterval=15 $DEB la64-device:/home/noctis/waydroid-desktop_0.4.0_aosc_loongarch64.deb
    have=$($SSH la64-device "sha256sum /home/noctis/libberberis_arm64-candidate.so" | cut -c1-64)
    [ "$have" = "$want" ] && break
    echo "transfer mismatch (attempt $attempt): $have"
    [ $attempt = 3 ] && exit 1
    sleep 5
done
SESSION_ENV="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
$SSH la64-device "env $SESSION_ENV waydroid session stop; sleep 3; waydroid status | head -1"
$SSH la64-root "bash -s" < $L/deploy-root-fz.sh
$SSH la64-device "nohup env $SESSION_ENV waydroid session start > /home/noctis/waydroid-session.log 2>&1 < /dev/null &"
start=$(date +%s)
for i in $(seq 1 60); do
    sleep 5
    v=$($SSH la64-root "timeout 10 $LXC /system/bin/getprop sys.boot_completed" 2>/dev/null)
    [ "$v" = "1" ] && { echo "boot_completed after $(( $(date +%s) - start )) s"; break; }
done
$SSH la64-root "$LXC /system/bin/sh -c 'for p in \$(pidof zygote64 system_server); do grep -m1 libberberis_arm64 /proc/\$p/maps; done' | head -2"
$SSH la64-root "$LXC /system/bin/getprop berberis.fz_ignore; echo '(empty = default on)'"
sleep 20
$SSH la64-root "$LXC /system/bin/logcat -b crash -d | head -20"
$SSH la64-root "bash -s" < $L/install-desktop-fz.sh
echo done
