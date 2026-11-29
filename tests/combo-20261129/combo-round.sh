#!/bin/bash
# Combined round before deployment: unread_destination, known_zero_upper
# and region_optimization (Berberis 7e0908cf, ed4a4453) together, with the
# current build (the deployed library is not touched):
#   1. the keyed-switch tests;
#   2. the device suite with the production test switches and with them
#      plus the three switches (in the background on the device, polled);
#   3. the kernels (p14-bench.sh) and insnmix as JIT hot regions and AOT
#      units, prod against all three.
# Dev box, from ~/aosp-la64, while the device is idle.
set -u
cd ~/aosp-la64
L=logs/combo-20261129/${ROUND:-r1}
mkdir -p $L
# Results are appended within a round; a repeated round starts afresh.
rm -f $L/targeted.txt $L/suites.txt
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
inside() {
    timeout ${2:-900} ssh la64-root "$LXC /system/bin/sh -c '$1'" < /dev/null
}
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null < /dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
O=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64
T=$O/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
echo "test binary $(sha256sum $T | cut -c1-8) library $(sha256sum $O/system/lib64/libberberis_arm64.so | cut -c1-8)" | tee $L/round.txt
scp -q $T la64-root:/root/co-stage
ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-cand && chmod 0755 /data/local/tmp/berberis-la64-tests-cand' < /root/co-stage && rm /root/co-stage" < /dev/null
F="NativeFpTest.KnownZeroUpper*:UnifiedIRTest.OptimizationKeepsEveryEntry:RegisterAllocationQuality.SwitchesDisabledByDefaultAndKeyedSeparately"
for env in "" "X=1"; do
    inside "cd /data/local/tmp && env $env ./berberis-la64-tests-cand --gtest_filter=$F > co-targeted.txt 2>&1; echo \"env [$env]\"; grep -E \"^.  (FAILED|PASSED) \" co-targeted.txt; grep -B2 -A14 Failure co-targeted.txt | head -80" 3600 | tee -a $L/targeted.txt
done
# Cross-exec children print their own "1 test." summaries.
if [ "$(grep "^.  PASSED " $L/targeted.txt | grep -vc " 1 test.$")" != 2 ] ||
    grep -q "^.  FAILED " $L/targeted.txt; then
    echo "targeted tests failed, stopping"
    echo done
    exit 0
fi
PROD=""
for s in HOME_VALUES HOME_RESIDENCY CALL_RETURN_FREQUENCY DATA_RECOVERY TRIVIAL_PARAMETERS COMPACT_BRANCHES \
         NARROW_RESULTS FP_MEMORY_DIRECT LAZY_FLAGS DEAD_PARAMETERS LAZY_FP_UPPER PC_RELATIVE_ADDRESSES; do
    PROD="$PROD BERBERIS_TEST_$s=1 BERBERIS_$s=1"
done
PROD="$PROD BERBERIS_NATIVE_TIES_AWAY=1"
ALL="BERBERIS_TEST_REGION_OPTIMIZATION=1 BERBERIS_REGION_OPTIMIZATION=1 BERBERIS_TEST_UNREAD_DESTINATION=1 BERBERIS_UNREAD_DESTINATION=1 BERBERIS_TEST_KNOWN_ZERO_UPPER=1 BERBERIS_KNOWN_ZERO_UPPER=1"
if [ -z "${SKIP_SUITES:-}" ]; then
    for mode in ${MODES:-production all}; do
        case $mode in
        default) env="" ;;
        production) env="$PROD" ;;
        all) env="$PROD $ALL" ;;
        esac
        # The ssh that starts the run can hang too: the run continues.
        inside "cd /data/local/tmp && rm -f co-suite-$mode.txt && (env $env ./berberis-la64-tests-cand > co-suite-$mode.txt 2>&1; echo SUITE_END \$? >> co-suite-$mode.txt) < /dev/null > /dev/null 2>&1 &" 60
        for i in $(seq 1 120); do
            sleep 30
            inside "grep -q SUITE_END /data/local/tmp/co-suite-$mode.txt" 60 && break
        done
        {
            echo "suite $mode:"
            inside "grep -E \"^.  (PASSED|FAILED) |SUITE_END\" /data/local/tmp/co-suite-$mode.txt | grep -v \" 1 test.\$\"" 60
            inside "grep -E \"^.  FAILED  .\" /data/local/tmp/co-suite-$mode.txt | head -20" 60
        } | tee -a $L/suites.txt
    done
fi
[ -n "${SKIP_BENCH:-}" ] && { echo done; exit 0; }
P="BERBERIS_HOME_VALUES=1,BERBERIS_HOME_RESIDENCY=1,BERBERIS_CALL_RETURN_FREQUENCY=1"
C=${CONFIGS:-"prod:$P all:$P,BERBERIS_REGION_OPTIMIZATION=1,BERBERIS_UNREAD_DESTINATION=1,BERBERIS_KNOWN_ZERO_UPPER=1"}
NAME=combo-20261129-${ROUND:-r1} CONFIGS="$C" \
    bash lineage-waydroid-loongarch64/tests/p14-20261121/p14-bench.sh > $L/kernels.txt 2>&1
grep -E "candidate|broker|exit=|hit lines|ERROR|device in use" $L/kernels.txt
for b in contract vector scalar; do
    python3 logs/fp-overhead-20261113/summarize_bench.py logs/p14-20261121/combo-20261129-${ROUND:-r1}/bench-$b fj-prod |
        tee $L/kernels-$b.txt
done
NAME=combo-${ROUND:-r1} CONFIGS="$C" \
    bash lineage-waydroid-loongarch64/tests/insnmix-20261124/insnmix-bench.sh > $L/insnmix.txt 2>&1
tail -40 $L/insnmix.txt
echo done
