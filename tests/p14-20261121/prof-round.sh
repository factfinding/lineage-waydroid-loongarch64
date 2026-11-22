#!/bin/bash
# P1.4 whole-run profiles of ControlLoops-flt and scimark sparse (dev box, from
# ~/aosp-la64): JIT hot regions with home values and residency (fj-hr) against
# function units with home values (fa-home) and with residency as well (fa-hr).
# Needs the home and hr test brokers (p14-broker.py) and /root/<variant>.env.
set -u
cd ~/aosp-la64
L=logs/p14-20261121/prof
TMP_HOST=/home/noctis/.local/share/waydroid/data/local/tmp
mkdir -p $L
run() {  # NAME VARIANT CPUMASK DUMP BINARY ARGS...
    local n=$1 v=$2 mask=$3 at=$4
    shift 4
    ssh la64-root "rm -rf /root/p14-prof-$n && python3 /root/p14-prof.py /root/p14-prof-$n /root/$v.env $mask $at $*"
    rm -rf $L/$n
    mkdir -p $L/$n
    ssh la64-root "cd /root/p14-prof-$n && tar -cf - regions.json maps.txt samples.txt code.bin stdout.txt stderr.txt" |
        tar -xf - -C $L/$n
}
for tag in home hr; do
    rm -rf $L/store-$tag
    mkdir -p $L/store-$tag
    ssh la64-root "cd $TMP_HOST/p14-aot-$tag/store && tar -cf - *.aot" | tar -xf - -C $L/store-$tag
done
CL=/data/app/p14-bench/contract/aarch64/ControlLoops-flt
SP=/data/app/p14-bench/contract/aarch64/scimark
for round in 1 2; do
    for v in fj-hr fa-home fa-hr; do
        echo "cl-$v-$round $(run cl-$v-$round $v 5 3 $CL 2560 17)"
    done
    for v in fj-hr fa-hr; do
        echo "sp-$v-$round $(run sp-$v-$round $v 5 2 $SP sparse 16384)"
    done
done
echo done
