#!/bin/bash
# scimark sparse: whole-run profiles of JIT hot regions (fj-prod) against
# version 2 function units (fa-prod), production switches, contract build,
# with per-instruction disassembly of the hottest region and unit. Runs on the
# dev box from ~/aosp-la64 while the device is idle; the deployed library,
# broker and store are not touched.
#
# Stages the benchmarks and the candidate library through p14-bench.sh (sparse
# only, one round), restarts the prod test broker, profiles ROUNDS (default 2)
# runs of each variant with p14-prof.py, copies the broker's artifacts and
# stops it, then compares with p14-funcs.py.
set -u
cd ~/aosp-la64
T=lineage-waydroid-loongarch64/tests/p14-20261121
L=logs/sparse-aot-20261127
NAME=sparse-aot-20261127
B=lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py
TMP_HOST=/home/noctis/.local/share/waydroid/data/local/tmp
P="BERBERIS_HOME_VALUES=1,BERBERIS_HOME_RESIDENCY=1,BERBERIS_CALL_RETURN_FREQUENCY=1"
mkdir -p $L
# SKIP_STAGE=1 reuses the staging of an earlier run (the container must not
# have restarted since: PackageManager wipes /data/app/p14-bench).
if [ -z "${SKIP_STAGE:-}" ]; then
    NAME=$NAME CONFIGS="prod:$P" CASES=sparse ROUNDS=1 bash $T/p14-bench.sh > $L/stage.txt 2>&1
    grep -q "device in use" $L/stage.txt && { cat $L/stage.txt; echo done; exit 0; }
    grep -E "candidate|broker|exit=" $L/stage.txt
fi
S=logs/p14-20261121/$NAME
# One environment file per variant: the runner's ENV, then the variant's own,
# then BERBERIS_PROFILING=1 (the runner's ENV turns the perf map off, and
# p14-funcs.py names JIT regions from it).
python3 - $B $S/variants.json $L <<'EOF'
import json, runpy, sys
m = runpy.run_path(sys.argv[1])
variants = json.load(open(sys.argv[2]))
for v in ('fj-prod', 'fa-prod'):
    with open('%s/%s.env' % (sys.argv[3], v), 'w') as f:
        f.write('\n'.join(m['ENV'] + variants[v][1] + ['BERBERIS_PROFILING=1']) + '\n')
EOF
scp -q $L/fj-prod.env $L/fa-prod.env $T/p14-prof.py la64-root:/root/
ssh la64-root "python3 /root/p14-broker.py start prod $(echo $P | sed 's/,/ /g')" > $L/broker.txt 2>&1
echo "broker exit=$? $(tail -1 $L/broker.txt)"
run() {  # NAME VARIANT
    ssh la64-root "rm -rf /root/p14-prof-$1 && python3 /root/p14-prof.py /root/p14-prof-$1 /root/$2.env 5 2 /data/app/p14-bench/contract/aarch64/scimark sparse 16384"
    rm -rf $L/$1
    mkdir -p $L/$1
    ssh la64-root "cd /root/p14-prof-$1 && tar -cf - regions.json maps.txt samples.txt code.bin stdout.txt stderr.txt" |
        tar -xf - -C $L/$1
}
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on.log 2>&1
for round in $(seq 1 ${ROUNDS:-2}); do
    for v in fj-prod fa-prod; do
        echo "sp-$v-$round $(run sp-$v-$round $v)"
    done
done
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off.log 2>&1
rm -rf $L/store-prod
mkdir -p $L/store-prod
ssh la64-root "cd $TMP_HOST/p14-aot-prod/store && tar -cf - *.aot" | tar -xf - -C $L/store-prod
ssh la64-root "python3 /root/p14-broker.py stop"
G=benchmark-workspace/build-contract/aarch64/bin/scimark
python3 $T/p14-funcs.py $G fj=$L/sp-fj-prod-1 fa=$L/sp-fa-prod-1:$L/store-prod > $L/funcs-1.txt 2>&1
python3 $T/p14-funcs.py --dump SparseCompRow_matmult $G fj=$L/sp-fj-prod-1 \
    fa=$L/sp-fa-prod-1:$L/store-prod > $L/dump-1.txt 2>&1
head -40 $L/funcs-1.txt
echo done
