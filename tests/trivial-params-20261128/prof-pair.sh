#!/bin/bash
# Whole-run profiles of one kernel under two variants of a p14-bench.sh run
# (default fj-prod against fj-triv of trivial-20261128), with p14-funcs.py
# side by side and, if FUNC is set, the per-instruction dump of FUNC. Uses the
# staging and the candidate library that run left on the device (the
# container must not have restarted since); JIT variants only, unless STORE1
# and STORE2 name local copies of the brokers' artifacts. Dev box, from
# ~/aosp-la64, while the device is idle.
#
# usage: prof-pair.sh OUT BUILD DUMP_SECONDS BINARY [ARGS...]
set -u
cd ~/aosp-la64
OUT=$1 BUILD=$2 AT=$3 BIN=$4
shift 4
T=lineage-waydroid-loongarch64/tests/p14-20261121
S=logs/p14-20261121/${RUN:-trivial-20261128}
V1=${V1:-fj-prod} V2=${V2:-fj-triv}
B=lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py
mkdir -p $OUT
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; exit 0 ;;
esac
python3 - $B $S/variants.json $OUT $V1 $V2 <<'EOF'
import json, runpy, sys
m = runpy.run_path(sys.argv[1])
variants = json.load(open(sys.argv[2]))
for v in sys.argv[4:]:
    with open('%s/%s.env' % (sys.argv[3], v), 'w') as f:
        f.write('\n'.join(m['ENV'] + variants[v][1] + ['BERBERIS_PROFILING=1']) + '\n')
EOF
scp -q $OUT/$V1.env $OUT/$V2.env $T/p14-prof.py la64-root:/root/
logs/fp-overhead-20261113/quiet.sh on > $OUT/quiet-on.log 2>&1
for round in 1 2; do
    for v in $V1 $V2; do
        n=$v-$round
        ssh la64-root "rm -rf /root/p14-prof-pair && python3 /root/p14-prof.py /root/p14-prof-pair /root/$v.env 5 $AT /data/app/p14-bench/$BUILD/aarch64/$BIN $*" | tail -1
        rm -rf $OUT/$n
        mkdir -p $OUT/$n
        ssh la64-root "cd /root/p14-prof-pair && tar -cf - regions.json maps.txt samples.txt code.bin stdout.txt stderr.txt" 2>/dev/null |
            tar -xf - -C $OUT/$n 2>/dev/null
    done
done
logs/fp-overhead-20261113/quiet.sh off > $OUT/quiet-off.log 2>&1
G=benchmark-workspace/build-$BUILD/aarch64/bin/$BIN
for round in 1 2; do
    python3 $T/p14-funcs.py $G a=$OUT/$V1-$round${STORE1:+:$STORE1} b=$OUT/$V2-$round${STORE2:+:$STORE2} \
        > $OUT/funcs-$round.txt 2>&1
done
[ -n "${FUNC:-}" ] && python3 $T/p14-funcs.py --dump $FUNC $G a=$OUT/$V1-1${STORE1:+:$STORE1} \
    b=$OUT/$V2-1${STORE2:+:$STORE2} > $OUT/dump-1.txt 2>&1
head -14 $OUT/funcs-1.txt
head -14 $OUT/funcs-2.txt
