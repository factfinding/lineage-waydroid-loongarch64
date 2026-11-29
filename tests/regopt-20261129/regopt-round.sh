#!/bin/bash
# berberis.region_optimization (known-bits folding, CSE, dead-node removal;
# off since 2026-11-09, when small JIT regions regressed) measured again on
# the deployed library, now also as function-level AOT units: kernels
# (p14-bench.sh) and insnmix, prod against regopt (prod plus
# BERBERIS_REGION_OPTIMIZATION=1, for the consumers and the test AOT
# broker alike). No code change; a pinned copy of the library, so that
# builds during the round do not matter.
# Dev box, from ~/aosp-la64, while the device is idle.
set -u
cd ~/aosp-la64
L=logs/regopt-20261129/${ROUND:-r1}
mkdir -p $L
cp lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so $L/lib.so
echo "library $(sha256sum $L/lib.so | cut -c1-8)" | tee $L/round.txt
P="BERBERIS_HOME_VALUES=1,BERBERIS_HOME_RESIDENCY=1,BERBERIS_CALL_RETURN_FREQUENCY=1"
C=${CONFIGS:-"prod:$P regopt:$P,BERBERIS_REGION_OPTIMIZATION=1"}
LIB=$L/lib.so NAME=regopt-20261129-${ROUND:-r1} CONFIGS="$C" \
    bash lineage-waydroid-loongarch64/tests/p14-20261121/p14-bench.sh > $L/kernels.txt 2>&1
grep -E "candidate|broker|exit=|hit lines|ERROR|device in use" $L/kernels.txt
for b in contract vector scalar; do
    python3 logs/fp-overhead-20261113/summarize_bench.py logs/p14-20261121/regopt-20261129-${ROUND:-r1}/bench-$b fj-prod |
        tee $L/kernels-$b.txt
done
LIB=$L/lib.so NAME=regopt-${ROUND:-r1} CONFIGS="$C" \
    bash lineage-waydroid-loongarch64/tests/insnmix-20261124/insnmix-bench.sh > $L/insnmix.txt 2>&1
tail -40 $L/insnmix.txt
echo done
