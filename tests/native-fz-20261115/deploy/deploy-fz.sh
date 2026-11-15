#!/bin/bash
# Deploy library 8a8ab7f9 (Berberis 8be66e47) and persist berberis.native_fz=1
# (user-approved 2026-11-15). Runs on the dev box from ~/aosp-la64; follows
# DEVICE.md "Deploy a Berberis candidate".
cd ~/aosp-la64
L=logs/deploy-20261115
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
LIB=logs/native-fz-20261115/fz/libberberis_arm64.so
want=$(sha256sum $LIB | cut -c1-64)
echo "candidate $want"
case $want in 8a8ab7f9*) ;; *) echo "unexpected candidate"; exit 1 ;; esac
scp -q -o ServerAliveInterval=15 $LIB la64-device:/home/noctis/libberberis_arm64-candidate.so
have=$($SSH la64-device "sha256sum /home/noctis/libberberis_arm64-candidate.so" | cut -c1-64)
[ "$have" = "$want" ] || { echo "transfer mismatch $have"; exit 1; }
SESSION_ENV="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
$SSH la64-device "env $SESSION_ENV waydroid session stop; sleep 3; waydroid status"
sed "s/-deferred-flags\$/-native-fz/" $L/deploy-root.sh > $L/deploy-root-fz.sh
grep -n "native-fz" $L/deploy-root-fz.sh || { echo "deploy script not prepared"; exit 1; }
$SSH la64-root "bash -s" < $L/deploy-root-fz.sh
$SSH la64-root "python3 - native-fz-switches berberis.native_fz" < logs/deploy-20261114/persist-switches.py
$SSH la64-device "nohup env $SESSION_ENV waydroid session start > /home/noctis/waydroid-session.log 2>&1 < /dev/null &"
start=$(date +%s)
for i in $(seq 1 60); do
    sleep 5
    v=$($SSH la64-root "timeout 10 $LXC /system/bin/getprop sys.boot_completed" 2>/dev/null)
    [ "$v" = "1" ] && { echo "boot_completed after $(( $(date +%s) - start )) s"; break; }
done
$SSH la64-root "$LXC /system/bin/sh -c 'getprop | grep berberis\\.' | sort"
$SSH la64-root "$LXC /system/bin/sh -c 'for p in \$(pidof zygote64 system_server); do grep -m1 libberberis_arm64 /proc/\$p/maps; done' | head -2; sha256sum /var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so"
$SSH la64-root "$LXC /system/bin/logcat -b crash -d | head -20"
sleep 30
$SSH la64-root "cat /sys/fs/cgroup/lxc.payload.waydroid/berberis_aot/cpu.idle 2>&1; for p in \$(pgrep -f '^/system/bin/berberis_aot_worker'); do echo worker \$p; cat /proc/\$p/cgroup; chrt -p \$p; done"
echo done
