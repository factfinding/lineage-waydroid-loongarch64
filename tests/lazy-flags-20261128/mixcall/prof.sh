#!/bin/bash
# Whole-run profiles of insnmix call from AOT function units (fa-prod and
# fa-lazy of the insnmix round lazy3), with the candidate library and staging
# that round left on the device. Starts and stops its own brokers. Dev box,
# from ~/aosp-la64, while the device is idle.
set -u
cd ~/aosp-la64
T=lineage-waydroid-loongarch64/tests
S=logs/insnmix-20261124/lazy3
B=lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py
L=logs/lazy-flags-20261128/mixcall
P="BERBERIS_HOME_VALUES=1 BERBERIS_HOME_RESIDENCY=1 BERBERIS_CALL_RETURN_FREQUENCY=1 BERBERIS_TRIVIAL_PARAMETERS=1"
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; exit 0 ;;
esac
VARIANTS=${VARIANTS:-fa-prod fa-lazy}
python3 - $B $S/variants.json $L $VARIANTS <<'PY'
import json, runpy, sys
m = runpy.run_path(sys.argv[1])
variants = json.load(open(sys.argv[2]))
for v in sys.argv[4:]:
    with open('%s/%s.env' % (sys.argv[3], v), 'w') as f:
        f.write('\n'.join(m['ENV'] + variants[v][1] + ['BERBERIS_PROFILING=1']) + '\n')
PY
for v in $VARIANTS; do scp -q $L/$v.env la64-root:/root/$v.env; done
scp -q $T/p14-20261121/p14-prof.py la64-root:/root/
scp -q $T/p14-20261121/p14-broker.py la64-root:/root/p14-broker.py
ssh la64-root "python3 /root/p14-broker.py stop"
ssh la64-root "python3 /root/p14-broker.py start prod $P" > $L/broker-prod.txt 2>&1; echo "broker prod $(tail -1 $L/broker-prod.txt)"
ssh la64-root "python3 /root/p14-broker.py start lazy $P BERBERIS_LAZY_FLAGS=1" > $L/broker-lazy.txt 2>&1; echo "broker lazy $(tail -1 $L/broker-lazy.txt)"
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on.log 2>&1
for v in $VARIANTS; do
    n=$L/$v
    ssh la64-root "rm -rf /root/p14-mc && python3 /root/p14-prof.py /root/p14-mc /root/$v.env 5 0.5 /data/app/p14-bench/vector/aarch64/insnmix call 1" | tail -1 | sed "s/^/$v: /"
    rm -rf $n; mkdir -p $n
    ssh la64-root "cd /root/p14-mc && tar -cf - regions.json maps.txt samples.txt code.bin stdout.txt stderr.txt" 2>/dev/null | tar -xf - -C $n 2>/dev/null
done
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off.log 2>&1
for tag in prod lazy; do
    rm -rf $L/store-$tag
    mkdir -p $L/store-$tag
    ssh la64-root "tar -C /home/noctis/.local/share/waydroid/data/local/tmp/p14-aot-$tag/store -cf - ." |
        tar -xf - -C $L/store-$tag
done
ssh la64-root "python3 /root/p14-broker.py stop"
python3 $T/loop-inv-20261128/p14-overhead.py benchmark-workspace/build-vector/aarch64/bin/insnmix $(for v in $VARIANTS; do echo -n " call/${v#fa-}=$L/$v:$L/store-${v#fa-}"; done) > $L/overhead.txt 2>&1
cat $L/overhead.txt
