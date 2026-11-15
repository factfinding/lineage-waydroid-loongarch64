#!/bin/bash
# Deploy library eed51b80 (Berberis 42f77864: AOT policy and control interface;
# no new switch) as user-approved on 2026-11-15. Runs on the dev box from
# ~/aosp-la64; follows DEVICE.md "Deploy a Berberis candidate".
cd ~/aosp-la64
L=logs/deploy-20261115
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
LIB=logs/aot-control-20261115/out/libberberis_arm64.so
want=$(sha256sum $LIB | cut -c1-64)
echo "candidate $want"
case $want in eed51b80*) ;; *) echo "unexpected candidate"; exit 1 ;; esac
for attempt in 1 2 3; do
    scp -q -o ServerAliveInterval=15 $LIB la64-device:/home/noctis/libberberis_arm64-candidate.so
    have=$($SSH la64-device "sha256sum /home/noctis/libberberis_arm64-candidate.so" | cut -c1-64)
    [ "$have" = "$want" ] && break
    echo "transfer mismatch (attempt $attempt): $have"
    [ $attempt = 3 ] && exit 1
    sleep 5
done
echo "before: published system artifacts $($SSH la64-root "ls /home/noctis/.local/share/waydroid/data/misc/berberis-aot | grep -c '\.meta\$'")"
SESSION_ENV="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
$SSH la64-device "env $SESSION_ENV waydroid session stop; sleep 3; waydroid status"
sed "s/-deferred-flags\$/-aot-control/" $L/deploy-root.sh > $L/deploy-root-control.sh
grep -n "aot-control" $L/deploy-root-control.sh || { echo "deploy script not prepared"; exit 1; }
$SSH la64-root "bash -s" < $L/deploy-root-control.sh
$SSH la64-device "nohup env $SESSION_ENV waydroid session start > /home/noctis/waydroid-session.log 2>&1 < /dev/null &"
start=$(date +%s)
for i in $(seq 1 60); do
    sleep 5
    v=$($SSH la64-root "timeout 10 $LXC /system/bin/getprop sys.boot_completed" 2>/dev/null)
    [ "$v" = "1" ] && { echo "boot_completed after $(( $(date +%s) - start )) s"; break; }
done
$SSH la64-root "$LXC /system/bin/sh -c 'getprop | grep -c berberis\\.'"
$SSH la64-root "$LXC /system/bin/sh -c 'for p in \$(pidof zygote64 system_server); do grep -m1 libberberis_arm64 /proc/\$p/maps; done' | head -2; sha256sum /var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so"
$SSH la64-root "$LXC /system/bin/logcat -b crash -d | head -20"
sleep 60
$SSH la64-root "$LXC /system/bin/logcat -d | grep -E 'berberis-aot: (reconciled|compile of|private compile|compilers use)' | tail -8"
$SSH la64-root "for p in \$(pgrep -f '^/system/bin/berberis_aot_worker'); do echo worker \$p \$(tr '\\0' ' ' < /proc/\$p/cmdline | cut -c1-120); cat /proc/\$p/cgroup; chrt -p \$p | head -1; done"
echo done
echo "== control interface on the deployed broker"
$SSH la64-root "timeout 120 $LXC /system/bin/berberis_aot ctl status" | python3 -c "import json,sys; d=json.load(sys.stdin); a=d['aot']; print('mode', a['mode'], 'paused', a['paused'], 'apps', len(a['apps']), 'store', a['store'], 'queue', a['queue'], 'active', (a['active'] or {}).get('path'), 'jit apps', len(d['jit'] or {}))"
