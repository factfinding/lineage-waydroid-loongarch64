#!/bin/bash
# berberis.invariant_parameters and berberis.cold_home_values: stage the
# current test binary and run the device suite by default, with the
# production switches (trivial_parameters included), with each new switch and
# with both; then the kernels (p14-bench.sh: JIT hot regions and function
# units) and insnmix in the same four configurations on the candidate
# library. Runs on the dev box from ~/aosp-la64 while the device is idle; the
# deployed library is not touched. MODES selects suites, SKIP_BENCH=1 stops
# after them, SKIP_SUITES=1 skips them.
set -u
cd ~/aosp-la64
L=logs/loop-inv-20261128
mkdir -p $L
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
T=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
echo "test binary $(sha256sum $T | cut -c1-8)"
PROD="BERBERIS_TEST_HOME_VALUES=1 BERBERIS_HOME_VALUES=1 BERBERIS_TEST_HOME_RESIDENCY=1 BERBERIS_HOME_RESIDENCY=1 BERBERIS_TEST_CALL_RETURN_FREQUENCY=1 BERBERIS_CALL_RETURN_FREQUENCY=1 BERBERIS_TEST_DATA_RECOVERY=1 BERBERIS_DATA_RECOVERY=1 BERBERIS_TEST_TRIVIAL_PARAMETERS=1 BERBERIS_TRIVIAL_PARAMETERS=1"
INV="BERBERIS_TEST_INVARIANT_PARAMETERS=1 BERBERIS_INVARIANT_PARAMETERS=1"
COLD="BERBERIS_TEST_COLD_HOME_VALUES=1 BERBERIS_COLD_HOME_VALUES=1"
if [ -z "${SKIP_SUITES:-}" ]; then
    scp -q $T la64-root:/root/berberis-la64-tests-inv
    ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-inv && chmod 0755 /data/local/tmp/berberis-la64-tests-inv' < /root/berberis-la64-tests-inv && rm /root/berberis-la64-tests-inv"
    for mode in ${MODES:-default production inv cold both}; do
        case $mode in
        default) env="" ;;
        production) env="$PROD" ;;
        inv) env="$PROD $INV" ;;
        cold) env="$PROD $COLD" ;;
        both) env="$PROD $INV $COLD" ;;
        esac
        ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp && $env ./berberis-la64-tests-inv > /data/local/tmp/inv-suite-$mode.txt 2>&1'"
        summary=$(ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  (PASSED|FAILED) \" /data/local/tmp/inv-suite-$mode.txt | tail -2'")
        echo "suite $mode: $summary"
        ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  FAILED  .\" /data/local/tmp/inv-suite-$mode.txt | head -20'"
    done
fi
[ -n "${SKIP_BENCH:-}" ] && { echo done; exit 0; }
P="BERBERIS_HOME_VALUES=1,BERBERIS_HOME_RESIDENCY=1,BERBERIS_CALL_RETURN_FREQUENCY=1,BERBERIS_TRIVIAL_PARAMETERS=1"
C="prod:$P inv:$P,BERBERIS_INVARIANT_PARAMETERS=1 cold:$P,BERBERIS_COLD_HOME_VALUES=1 both:$P,BERBERIS_INVARIANT_PARAMETERS=1,BERBERIS_COLD_HOME_VALUES=1"
NAME=loopinv-20261128 CONFIGS="$C" \
    bash lineage-waydroid-loongarch64/tests/p14-20261121/p14-bench.sh > $L/kernels.txt 2>&1
grep -E "candidate|broker|exit=|hit lines|ERROR|device in use" $L/kernels.txt
for b in contract vector scalar; do
    python3 logs/fp-overhead-20261113/summarize_bench.py logs/p14-20261121/loopinv-20261128/bench-$b fj-prod |
        tee $L/kernels-$b.txt
done
NAME=loopinv CONFIGS="$C" \
    bash lineage-waydroid-loongarch64/tests/insnmix-20261124/insnmix-bench.sh > $L/insnmix.txt 2>&1
tail -40 $L/insnmix.txt
echo done
