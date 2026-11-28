#!/bin/bash
# berberis.lazy_flags: stage the current test binary and run the device
# suite by default, with the production switches (trivial_parameters
# included), with lazy_flags (data-driven recovery, as deployed), with
# lazy_flags and cold-stub recovery, and with lazy_flags plus LEAN (the code
# size switches of ../lean-code-20261128 to keep, default none); then the
# kernels (p14-bench.sh) and insnmix with CONFIGS (default prod and lazy) on
# the candidate library. Runs on the dev box from ~/aosp-la64 while the device
# is idle; the deployed library is not touched. MODES selects suites,
# SKIP_BENCH=1 stops after them, SKIP_SUITES=1 skips them.
set -u
cd ~/aosp-la64
L=logs/lazy-flags-20261128/r2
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
LAZY="BERBERIS_TEST_LAZY_FLAGS=1 BERBERIS_LAZY_FLAGS=1"
STUB=$(echo "$PROD" | sed -e 's/BERBERIS_TEST_DATA_RECOVERY=1 BERBERIS_DATA_RECOVERY=1//')
LEAN_ENV=""
for s in ${LEAN:-}; do
    S=$(echo $s | tr a-z A-Z)
    LEAN_ENV="$LEAN_ENV BERBERIS_TEST_$S=1 BERBERIS_$S=1"
done
if [ -z "${SKIP_SUITES:-}" ]; then
    scp -q $T la64-root:/root/berberis-la64-tests-lazy
    ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-lazy && chmod 0755 /data/local/tmp/berberis-la64-tests-lazy' < /root/berberis-la64-tests-lazy && rm /root/berberis-la64-tests-lazy"
    for mode in ${MODES:-default production lazy lazy-stub lazy-lean}; do
        case $mode in
        default) env="" ;;
        production) env="$PROD" ;;
        lazy) env="$PROD $LAZY" ;;
        lazy-stub) env="$STUB $LAZY" ;;
        lazy-lean) env="$PROD $LAZY $LEAN_ENV" ;;
        esac
        ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp && $env ./berberis-la64-tests-lazy > /data/local/tmp/lazy-suite-$mode.txt 2>&1'"
        summary=$(ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  (PASSED|FAILED) \" /data/local/tmp/lazy-suite-$mode.txt | tail -2'")
        echo "suite $mode: $summary"
        ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  FAILED  .\" /data/local/tmp/lazy-suite-$mode.txt | head -20'"
    done
fi
[ -n "${SKIP_BENCH:-}" ] && { echo done; exit 0; }
P="BERBERIS_HOME_VALUES=1,BERBERIS_HOME_RESIDENCY=1,BERBERIS_CALL_RETURN_FREQUENCY=1,BERBERIS_TRIVIAL_PARAMETERS=1"
C=${CONFIGS:-"prod:$P lazy:$P,BERBERIS_LAZY_FLAGS=1"}
NAME=lazy2-20261128 CONFIGS="$C" \
    bash lineage-waydroid-loongarch64/tests/p14-20261121/p14-bench.sh > $L/kernels.txt 2>&1
grep -E "candidate|broker|exit=|hit lines|ERROR|device in use" $L/kernels.txt
for b in contract vector scalar; do
    python3 logs/fp-overhead-20261113/summarize_bench.py logs/p14-20261121/lazy2-20261128/bench-$b fj-prod |
        tee $L/kernels-$b.txt
done
NAME=lazy2 CONFIGS="$C" \
    bash lineage-waydroid-loongarch64/tests/insnmix-20261124/insnmix-bench.sh > $L/insnmix.txt 2>&1
tail -40 $L/insnmix.txt
echo done
