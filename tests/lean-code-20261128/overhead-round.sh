#!/bin/bash
# Whole-run profiles of every kernel case in each build under JIT variants of a
# p14-bench.sh run (default fj-prod and fj-all of lean-20261128), classified
# by kind of host instruction (../loop-inv-20261128/p14-overhead.py). Uses the
# staging and the candidate library that run left on the device (the
# container must not have restarted since). Dev box, from ~/aosp-la64, while
# the device is idle. RUN, VARIANTS, BUILDS and CASES override the defaults.
set -u
cd ~/aosp-la64
T=lineage-waydroid-loongarch64/tests
S=logs/p14-20261121/${RUN:-lean-20261128}
B=lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py
L=logs/lean-code-20261128/overhead
VARIANTS=${VARIANTS:-fj-prod fj-all}
mkdir -p $L
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; exit 0 ;;
esac
python3 - $B $S/variants.json $L $VARIANTS <<'EOF'
import json, runpy, sys
m = runpy.run_path(sys.argv[1])
variants = json.load(open(sys.argv[2]))
for v in sys.argv[4:]:
    with open('%s/%s.env' % (sys.argv[3], v), 'w') as f:
        f.write('\n'.join(m['ENV'] + variants[v][1] + ['BERBERIS_PROFILING=1']) + '\n')
EOF
for v in $VARIANTS; do scp -q $L/$v.env la64-root:/root/$v.env; done
scp -q $T/p14-20261121/p14-prof.py la64-root:/root/
CASES=${CASES:-$(python3 -c "import runpy; print(' '.join(k for k in runpy.run_path('$B')['CASES'] if not k.startswith('mix-')))")}
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on.log 2>&1
for b in ${BUILDS:-contract vector scalar}; do
    for c in $CASES; do
        args=$(python3 -c "import runpy; print(' '.join(runpy.run_path('$B')['CASES']['$c']))")
        bin=${args%% *}
        for v in $VARIANTS; do
            n=$L/$b-$c-$v
            ssh la64-root "rm -rf /root/p14-ovh && python3 /root/p14-prof.py /root/p14-ovh /root/$v.env 5 ${DUMP:-2} /data/app/p14-bench/$b/aarch64/$args" | tail -1 |
                sed "s/^/$b $c $v: /"
            rm -rf $n
            mkdir -p $n
            ssh la64-root "cd /root/p14-ovh && tar -cf - regions.json maps.txt samples.txt code.bin stdout.txt stderr.txt" 2>/dev/null |
                tar -xf - -C $n 2>/dev/null
        done
    done
done
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off.log 2>&1
for b in ${BUILDS:-contract vector scalar}; do
    for c in $CASES; do
        args=$(python3 -c "import runpy; print(' '.join(runpy.run_path('$B')['CASES']['$c']))")
        bin=${args%% *}
        specs=""
        for v in $VARIANTS; do specs="$specs $c/${v#fj-}=$L/$b-$c-$v"; done
        python3 $T/loop-inv-20261128/p14-overhead.py benchmark-workspace/build-$b/aarch64/bin/$bin $specs 2>/dev/null |
            sed "s/^/$b /"
    done
done > $L/overhead${OUT:-}.txt 2>&1
cat $L/overhead${OUT:-}.txt
