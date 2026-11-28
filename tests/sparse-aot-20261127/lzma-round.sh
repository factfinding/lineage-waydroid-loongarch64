#!/bin/bash
# lzma under berberis.unit_tail_split: whole-run profiles of version 2
# function units with the production switches (fa-prod) against the same with
# unit_tail_split (fa-split), contract build, to find the encoder functions
# the split slows down. Runs on the dev box from ~/aosp-la64 while the device
# is idle; the deployed library, broker and store are not touched.
#
# Stages the benchmarks and the candidate library through p14-bench.sh (lzma
# only, one round), restarts the prod and split test brokers, profiles ROUNDS
# (default 2) runs of each variant with p14-prof.py, copies the brokers'
# artifacts and stops them, then compares with p14-funcs.py (FUNC, if set, is
# also dumped per instruction).
set -u
cd ~/aosp-la64
T=lineage-waydroid-loongarch64/tests/p14-20261121
L=logs/sparse-aot-20261127/lzma
NAME=lzma-tail-20261128
B=lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py
TMP_HOST=/home/noctis/.local/share/waydroid/data/local/tmp
P="BERBERIS_HOME_VALUES=1,BERBERIS_HOME_RESIDENCY=1,BERBERIS_CALL_RETURN_FREQUENCY=1"
mkdir -p $L
# SKIP_STAGE=1 reuses the staging of an earlier run (the container must not
# have restarted since: PackageManager wipes /data/app/p14-bench).
if [ -z "${SKIP_STAGE:-}" ]; then
    NAME=$NAME CONFIGS="prod:$P split:$P,BERBERIS_UNIT_TAIL_SPLIT=1" CASES=lzma ROUNDS=1 \
        bash $T/p14-bench.sh > $L/stage.txt 2>&1
    grep -q "device in use" $L/stage.txt && { cat $L/stage.txt; echo done; exit 0; }
    grep -E "candidate|broker|exit=|hit lines|ERROR" $L/stage.txt
fi
S=logs/p14-20261121/$NAME
# One environment file per variant: the runner's ENV, then the variant's own,
# then BERBERIS_PROFILING=1 (the runner's ENV turns the perf map off).
python3 - $B $S/variants.json $L <<'EOF'
import json, runpy, sys
m = runpy.run_path(sys.argv[1])
variants = json.load(open(sys.argv[2]))
for v in ('fa-prod', 'fa-split'):
    with open('%s/%s.env' % (sys.argv[3], v), 'w') as f:
        f.write('\n'.join(m['ENV'] + variants[v][1] + ['BERBERIS_PROFILING=1']) + '\n')
EOF
scp -q $L/fa-prod.env $L/fa-split.env $T/p14-prof.py la64-root:/root/
for tag in prod split; do
    extra=$P
    [ $tag = split ] && extra="$P,BERBERIS_UNIT_TAIL_SPLIT=1"
    ssh la64-root "python3 /root/p14-broker.py start $tag $(echo $extra | sed 's/,/ /g')" > $L/broker-$tag.txt 2>&1
    echo "broker $tag exit=$? $(tail -1 $L/broker-$tag.txt)"
done
run() {  # NAME VARIANT
    ssh la64-root "rm -rf /root/p14-prof-$1 && python3 /root/p14-prof.py /root/p14-prof-$1 /root/$2.env 5 1 /data/app/p14-bench/contract/aarch64/lzma 16"
    rm -rf $L/$1
    mkdir -p $L/$1
    ssh la64-root "cd /root/p14-prof-$1 && tar -cf - regions.json maps.txt samples.txt code.bin stdout.txt stderr.txt" |
        tar -xf - -C $L/$1
    grep LZMA_TIME $L/$1/stdout.txt | tail -1
}
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on.log 2>&1
for round in $(seq 1 ${ROUNDS:-2}); do
    for v in fa-prod fa-split; do
        echo "lz-$v-$round $(run lz-$v-$round $v)"
    done
done
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off.log 2>&1
for tag in prod split; do
    rm -rf $L/store-$tag
    mkdir -p $L/store-$tag
    ssh la64-root "cd $TMP_HOST/p14-aot-$tag/store && tar -cf - *.aot" | tar -xf - -C $L/store-$tag
done
ssh la64-root "python3 /root/p14-broker.py stop"
G=benchmark-workspace/build-contract/aarch64/bin/lzma
for round in $(seq 1 ${ROUNDS:-2}); do
    python3 $T/p14-funcs.py $G prod=$L/lz-fa-prod-$round:$L/store-prod \
        split=$L/lz-fa-split-$round:$L/store-split > $L/funcs-$round.txt 2>&1
done
if [ -n "${FUNC:-}" ]; then
    python3 $T/p14-funcs.py --dump $FUNC $G prod=$L/lz-fa-prod-1:$L/store-prod \
        split=$L/lz-fa-split-1:$L/store-split > $L/dump-1.txt 2>&1
fi
head -40 $L/funcs-1.txt
echo done
