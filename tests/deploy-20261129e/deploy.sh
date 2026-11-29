#!/bin/bash
# Deploy the library of Berberis ed4a4453 (7e0908cf:
# berberis.unread_destination and berberis.known_zero_upper, more scalar FP
# values keep stale upper parts; ed4a4453: berberis.region_optimization
# also optimizes function-level AOT units) and persist the three switches
# (deploy-root.sh, persist-switches.py). Checks the library
# hash prefix given as $1, stops the session as noctis, backs up and
# replaces the library and the configuration, restarts, and checks boot,
# library, switches, reconciliation and the AOT store rebuild. Runs on the dev
# box (user-approved 2026-11-29: "部署吧").
cd ~/aosp-la64
T=lineage-waydroid-loongarch64/tests/deploy-20261129e
L=logs/deploy-20261129e
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
mkdir -p $L
LIB=$L/libberberis_arm64.so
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
scp -q $T/persist-switches.py la64-root:/root/persist-switches.py
echo "container before: $($SSH la64-root "lxc-info -P /var/lib/waydroid/lxc -n waydroid | grep State")"
echo "foreground before: $($SSH la64-root "timeout 10 $LXC /system/bin/sh -c 'dumpsys activity activities | grep -m1 topResumedActivity'" 2>/dev/null)"
status() {
    out=$($SSH la64-root "timeout 30 $LXC /system/bin/berberis_aot ctl status" 2>/dev/null)
    [ -z "$out" ] && { echo "unavailable"; return; }
    echo "$out" | python3 -c "
import json, sys
a = json.load(sys.stdin)['aot']
s = a['system']
on = [(x['package'], x['published'], x['jobs']) for x in a['apps'] if x['policy'] == 'on']
print('system %d/%d no_entry %d failed %d; running %s; on %s' % (s['published'], s['jobs'],
      s['no_entry'], s['failed'],
      [('system:' if r.get('system') else '') + r['path'].split('/')[-1] for r in a['running']], on))"
}
# The store on the host side: inventory time and size, artifact and profile counts.
cat > $L/aot-inventory.sh <<'EOF'
S=/home/noctis/.local/share/waydroid/data/misc/berberis-aot
rows=$(($(wc -l < $S/packages) - 1))
aot=$(find $S -maxdepth 1 -name '*.aot' | wc -l)
profiles=$(find $S -maxdepth 1 -name '*.profile' | wc -l)
echo "packages $(stat -c %y $S/packages | cut -c1-19) rows $rows artifacts $aot profiles $profiles"
EOF
scp -q $L/aot-inventory.sh la64-root:/root/aot-inventory.sh
inventory() {
    $SSH la64-root "bash /root/aot-inventory.sh"
}
echo "aot before: $(status)"
echo "inventory before: $(inventory)"
SESSION_ENV="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
$SSH la64-device "env $SESSION_ENV waydroid session stop; sleep 3; waydroid status | head -1"
$SSH la64-root "bash -s" < $T/deploy-root.sh
$SSH la64-device "nohup env $SESSION_ENV waydroid session start > /home/noctis/waydroid-session.log 2>&1 < /dev/null &"
start=$(date +%s)
for i in $(seq 1 60); do
    sleep 5
    v=$($SSH la64-root "timeout 10 $LXC /system/bin/getprop sys.boot_completed" 2>/dev/null)
    [ "$v" = "1" ] && { echo "boot_completed after $(( $(date +%s) - start )) s"; break; }
done
echo "container library: $($SSH la64-root "$LXC /system/bin/sha256sum /system/lib64/libberberis_arm64.so" | cut -c1-16)"
for p in unread_destination known_zero_upper region_optimization pc_relative_addresses native_ties_away lazy_fp_upper host_libm leaf_host_calls compact_branches narrow_results fp_memory_direct lazy_flags dead_parameters short_dispatch trivial_parameters \
         data_recovery home_values home_residency call_return_frequency aot_function_units aot_profile_units background_gear_up unified_native; do
    echo "berberis.$p=[$($SSH la64-root "$LXC /system/bin/getprop berberis.$p")]"
done
echo "berberis lines in waydroid_base.prop: $($SSH la64-root "grep -c '^berberis' /var/lib/waydroid/waydroid_base.prop")"
r=""
for i in $(seq 1 12); do
    r=$($SSH la64-root "$LXC /system/bin/logcat -d -s BerberisAotManager" 2>/dev/null | grep -E "Reconciled|rejected" | tail -2)
    [ -n "$r" ] && break
    sleep 10
done
echo "reconcile: $r"
echo "inventory after: $(inventory)"
echo "berberis_aot: $($SSH la64-root "$LXC /system/bin/pidof berberis_aot")"
for i in 1 2 3 4; do
    echo "aot +$((i * 30)) s: $(status)"
    sleep 30
done
$SSH la64-root "$LXC /system/bin/logcat -b crash -d | head -20"
echo done
