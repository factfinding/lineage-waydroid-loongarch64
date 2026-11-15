#!/bin/bash
# Deploy library 40c00141 (Berberis 09b4839b) and persist
# berberis.deferred_fpsr_flags=1 (user-approved 2026-11-15). Runs on the dev
# box from ~/aosp-la64; follows DEVICE.md "Deploy a Berberis candidate".
cd ~/aosp-la64
L=logs/deploy-20261115
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
LIB=logs/inline-20261115/inline/libberberis_arm64.so
want=$(sha256sum $LIB | cut -c1-64)
echo "candidate $want"
case $want in 40c00141*) ;; *) echo "unexpected candidate"; exit 1 ;; esac
scp -q -o ServerAliveInterval=15 $LIB la64-device:/home/noctis/libberberis_arm64-candidate.so
have=$($SSH la64-device "sha256sum /home/noctis/libberberis_arm64-candidate.so" | cut -c1-64)
[ "$have" = "$want" ] || { echo "transfer mismatch $have"; exit 1; }
SESSION_ENV="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
$SSH la64-device "env $SESSION_ENV waydroid session stop; sleep 3; waydroid status"
sed "s/-chained-fp\$/-deferred-flags/" logs/fpenv-20261114/deploy/deploy-root.sh 2>/dev/null > $L/deploy-root.sh || \
  sed "s/-chained-fp\$/-deferred-flags/" lineage-waydroid-loongarch64/tests/fpenv-20261114/deploy/deploy-root.sh > $L/deploy-root.sh
grep -n "deferred-flags" $L/deploy-root.sh || { echo "deploy script not prepared"; exit 1; }
$SSH la64-root "bash -s" < $L/deploy-root.sh
$SSH la64-root "python3 - deferred-flags-switches berberis.deferred_fpsr_flags" < logs/deploy-20261114/persist-switches.py
$SSH la64-device "nohup env $SESSION_ENV waydroid session start > /home/noctis/waydroid-session.log 2>&1 < /dev/null &"
start=$(date +%s)
for i in $(seq 1 60); do
    sleep 5
    v=$($SSH la64-root "timeout 10 $LXC /system/bin/getprop sys.boot_completed" 2>/dev/null)
    [ "$v" = "1" ] && { echo "boot_completed after $(( $(date +%s) - start )) s"; break; }
done
$SSH la64-root "$LXC /system/bin/sh -c 'getprop | grep berberis\.' | sort"
$SSH la64-root "$LXC /system/bin/sh -c 'for p in \$(pidof zygote64 system_server); do grep -m1 libberberis_arm64 /proc/\$p/maps; done' | head -2; sha256sum /var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so"
$SSH la64-root "$LXC /system/bin/logcat -b crash -d | head -20"
sleep 30
$SSH la64-root "cat /sys/fs/cgroup/lxc.payload.waydroid/berberis_aot/cpu.idle 2>&1; cat /sys/fs/cgroup/lxc.payload.waydroid/berberis_aot/cgroup.procs 2>&1; for p in \$(pgrep -f '^/system/bin/berberis_aot_worker'); do echo worker \$p; cat /proc/\$p/cgroup; chrt -p \$p; ionice -p \$p 2>/dev/null; done; $LXC /system/bin/logcat -d | grep -i 'idle cgroup\|compiler cgroup' | tail -3"
echo done
