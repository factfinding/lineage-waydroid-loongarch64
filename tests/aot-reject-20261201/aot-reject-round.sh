#!/bin/bash
# berberis.aot_rejection_cache and the AOT lookup diagnostics, with the
# current build (the deployed library is not touched):
#   1. MappedAotTest.* without and with BERBERIS_AOT_REJECTION_CACHE=1;
#   2. the device suite by default, with the production test switches, and
#      with them plus BERBERIS_AOT_REJECTION_CACHE=1 (each in the background
#      on the device and polled).
# The change does not touch generated code, so there are no kernel runs.
# Dev box, from ~/aosp-la64, while the device is idle. SKIP_SUITES=1 and MODES
# as in the earlier rounds.
set -u
cd ~/aosp-la64
L=logs/aot-reject-20261201/${ROUND:-r1}
mkdir -p $L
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
scp -q $T la64-root:/root/ar-stage
ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-cand && chmod 0755 /data/local/tmp/berberis-la64-tests-cand' < /root/ar-stage && rm /root/ar-stage" < /dev/null
F="MappedAotTest.*"
for env in "" "BERBERIS_AOT_REJECTION_CACHE=1"; do
    inside "cd /data/local/tmp && env $env ./berberis-la64-tests-cand --gtest_filter=$F > ar-targeted.txt 2>&1; echo \"env [$env]\"; grep -E \"^.  (FAILED|PASSED) \" ar-targeted.txt; grep -B2 -A14 Failure ar-targeted.txt | head -80" 3600 | tee -a $L/targeted.txt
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
         NARROW_RESULTS FP_MEMORY_DIRECT LAZY_FLAGS DEAD_PARAMETERS LAZY_FP_UPPER PC_RELATIVE_ADDRESSES \
         REGION_OPTIMIZATION UNREAD_DESTINATION KNOWN_ZERO_UPPER; do
    PROD="$PROD BERBERIS_TEST_$s=1 BERBERIS_$s=1"
done
PROD="$PROD BERBERIS_NATIVE_TIES_AWAY=1"
if [ -z "${SKIP_SUITES:-}" ]; then
    for mode in ${MODES:-default production reject}; do
        case $mode in
        default) env="" ;;
        production) env="$PROD" ;;
        reject) env="$PROD BERBERIS_AOT_REJECTION_CACHE=1" ;;
        esac
        # The ssh that starts the run can hang too: the run continues.
        inside "cd /data/local/tmp && rm -f ar-suite-$mode.txt && (env $env ./berberis-la64-tests-cand > ar-suite-$mode.txt 2>&1; echo SUITE_END \$? >> ar-suite-$mode.txt) < /dev/null > /dev/null 2>&1 &" 60
        for i in $(seq 1 120); do
            sleep 30
            inside "grep -q SUITE_END /data/local/tmp/ar-suite-$mode.txt" 60 && break
        done
        {
            echo "suite $mode:"
            inside "grep -E \"^.  (PASSED|FAILED) |SUITE_END\" /data/local/tmp/ar-suite-$mode.txt | grep -v \" 1 test.\$\"" 60
            inside "grep -E \"^.  FAILED  .\" /data/local/tmp/ar-suite-$mode.txt | head -20" 60
        } | tee -a $L/suites.txt
    done
fi
echo done
