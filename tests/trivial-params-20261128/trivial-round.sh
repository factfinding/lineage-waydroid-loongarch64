#!/bin/bash
# berberis.trivial_parameters (with berberis.unit_tail_split): stage the
# current test binary and run the device suite by default, with the
# production switches, with production plus trivial_parameters, and with both
# new switches; then the kernels (p14-bench.sh: JIT hot regions and function
# units) and insnmix in the same three configurations on the candidate
# library. Runs on the dev box from ~/aosp-la64 while the device is idle; the
# deployed library is not touched. MODES selects suites, SKIP_BENCH=1 stops
# after them. The split mode and configuration need
# ../sparse-aot-20261127/unit-tail-split.diff; without it they measure the
# same code as trivial.
set -u
cd ~/aosp-la64
L=logs/trivial-params-20261128
mkdir -p $L
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
T=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
echo "test binary $(sha256sum $T | cut -c1-8)"
scp -q $T la64-root:/root/berberis-la64-tests-triv
ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-triv && chmod 0755 /data/local/tmp/berberis-la64-tests-triv' < /root/berberis-la64-tests-triv && rm /root/berberis-la64-tests-triv"
PROD="BERBERIS_TEST_HOME_VALUES=1 BERBERIS_HOME_VALUES=1 BERBERIS_TEST_HOME_RESIDENCY=1 BERBERIS_HOME_RESIDENCY=1 BERBERIS_TEST_CALL_RETURN_FREQUENCY=1 BERBERIS_CALL_RETURN_FREQUENCY=1 BERBERIS_TEST_DATA_RECOVERY=1 BERBERIS_DATA_RECOVERY=1"
TRIV="BERBERIS_TEST_TRIVIAL_PARAMETERS=1 BERBERIS_TRIVIAL_PARAMETERS=1"
for mode in ${MODES:-default production trivial split}; do
    case $mode in
    default) env="" ;;
    production) env="$PROD" ;;
    trivial) env="$PROD $TRIV" ;;
    split) env="$PROD $TRIV BERBERIS_TEST_UNIT_TAIL_SPLIT=1 BERBERIS_UNIT_TAIL_SPLIT=1" ;;
    esac
    ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp && $env ./berberis-la64-tests-triv > /data/local/tmp/triv-suite-$mode.txt 2>&1'"
    summary=$(ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  (PASSED|FAILED) \" /data/local/tmp/triv-suite-$mode.txt | tail -2'")
    echo "suite $mode: $summary"
    ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  FAILED  .\" /data/local/tmp/triv-suite-$mode.txt | head -20'"
done
[ -n "${SKIP_BENCH:-}" ] && { echo done; exit 0; }
P="BERBERIS_HOME_VALUES=1,BERBERIS_HOME_RESIDENCY=1,BERBERIS_CALL_RETURN_FREQUENCY=1"
C="prod:$P triv:$P,BERBERIS_TRIVIAL_PARAMETERS=1 split:$P,BERBERIS_TRIVIAL_PARAMETERS=1,BERBERIS_UNIT_TAIL_SPLIT=1"
NAME=trivial-20261128 CONFIGS="$C" \
    bash lineage-waydroid-loongarch64/tests/p14-20261121/p14-bench.sh > $L/kernels.txt 2>&1
grep -E "candidate|broker|exit=|hit lines|ERROR|device in use" $L/kernels.txt
for b in contract vector scalar; do
    python3 logs/fp-overhead-20261113/summarize_bench.py logs/p14-20261121/trivial-20261128/bench-$b fj-prod |
        tee $L/kernels-$b.txt
done
NAME=trivial CONFIGS="$C" \
    bash lineage-waydroid-loongarch64/tests/insnmix-20261124/insnmix-bench.sh > $L/insnmix.txt 2>&1
tail -40 $L/insnmix.txt
echo done
