#!/bin/bash
# berberis.lazy_fp_upper round with the current build (the deployed library
# is not touched):
#   1. the new and the related tests (lazy upper, recovery, keyed switches);
#   2. the device suite by default, with the production test switches, and
#      with them plus lazy_fp_upper (each in the background on the device and
#      polled: the ssh of a full suite has hung after the run);
#   3. the kernels (p14-bench.sh) and insnmix as JIT hot regions and AOT
#      units, prod against lazyup (prod plus BERBERIS_LAZY_FP_UPPER=1).
# Dev box, from ~/aosp-la64, while the device is idle. SKIP_SUITES=1,
# SKIP_BENCH=1 and MODES as in the earlier rounds.
set -u
cd ~/aosp-la64
L=logs/lazyupper-20261129/${ROUND:-r1}
mkdir -p $L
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
scp -q $T la64-root:/root/lu-stage
ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-cand && chmod 0755 /data/local/tmp/berberis-la64-tests-cand' < /root/lu-stage && rm /root/lu-stage" < /dev/null
F="NativeFpTest.LazyFpUpper*:NativeFpTest.DisabledByDefaultAndKeyedSeparately:UnifiedNativeTest.LazyFpUpper*:UnifiedNativeTest.DataRecovery*:UnifiedNativeTest.RealPageFault*:RecoveryTable*:RecoveryMap*:RegisterAllocationQuality.SwitchesDisabledByDefaultAndKeyedSeparately"
inside "cd /data/local/tmp && ./berberis-la64-tests-cand --gtest_filter=$F > lu-targeted.txt 2>&1; grep -E \"^.  (OK|FAILED|PASSED) |LAZY_FP_UPPER\" lu-targeted.txt; grep -B2 -A14 Failure lu-targeted.txt | head -80" 3600 | tee $L/targeted.txt
if ! grep -q "^.  PASSED " $L/targeted.txt || grep -q "^.  FAILED " $L/targeted.txt; then
    echo "targeted tests failed, stopping"
    echo done
    exit 0
fi
PROD=""
for s in HOME_VALUES HOME_RESIDENCY CALL_RETURN_FREQUENCY DATA_RECOVERY TRIVIAL_PARAMETERS COMPACT_BRANCHES \
         NARROW_RESULTS FP_MEMORY_DIRECT LAZY_FLAGS DEAD_PARAMETERS; do
    PROD="$PROD BERBERIS_TEST_$s=1 BERBERIS_$s=1"
done
LAZYUP="BERBERIS_TEST_LAZY_FP_UPPER=1 BERBERIS_LAZY_FP_UPPER=1"
if [ -z "${SKIP_SUITES:-}" ]; then
    for mode in ${MODES:-default production lazyup}; do
        case $mode in
        default) env="" ;;
        production) env="$PROD" ;;
        lazyup) env="$PROD $LAZYUP" ;;
        esac
        # The ssh that starts the run can hang too: the run continues.
        inside "cd /data/local/tmp && rm -f lu-suite-$mode.txt && (env $env ./berberis-la64-tests-cand > lu-suite-$mode.txt 2>&1; echo SUITE_END \$? >> lu-suite-$mode.txt) < /dev/null > /dev/null 2>&1 &" 60
        for i in $(seq 1 120); do
            sleep 30
            inside "grep -q SUITE_END /data/local/tmp/lu-suite-$mode.txt" 60 && break
        done
        {
            echo "suite $mode:"
            inside "grep -E \"^.  (PASSED|FAILED) |SUITE_END\" /data/local/tmp/lu-suite-$mode.txt | grep -v \" 1 test.\$\"" 60
            inside "grep -E \"^.  FAILED  .\" /data/local/tmp/lu-suite-$mode.txt | head -20" 60
        } | tee -a $L/suites.txt
    done
fi
[ -n "${SKIP_BENCH:-}" ] && { echo done; exit 0; }
P="BERBERIS_HOME_VALUES=1,BERBERIS_HOME_RESIDENCY=1,BERBERIS_CALL_RETURN_FREQUENCY=1"
C=${CONFIGS:-"prod:$P lazyup:$P,BERBERIS_LAZY_FP_UPPER=1"}
NAME=lazyupper-20261129-${ROUND:-r1} CONFIGS="$C" \
    bash lineage-waydroid-loongarch64/tests/p14-20261121/p14-bench.sh > $L/kernels.txt 2>&1
grep -E "candidate|broker|exit=|hit lines|ERROR|device in use" $L/kernels.txt
for b in contract vector scalar; do
    python3 logs/fp-overhead-20261113/summarize_bench.py logs/p14-20261121/lazyupper-20261129-${ROUND:-r1}/bench-$b fj-prod |
        tee $L/kernels-$b.txt
done
NAME=lazyupper-${ROUND:-r1} CONFIGS="$C" \
    bash lineage-waydroid-loongarch64/tests/insnmix-20261124/insnmix-bench.sh > $L/insnmix.txt 2>&1
tail -40 $L/insnmix.txt
echo done
