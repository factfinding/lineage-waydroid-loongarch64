#!/bin/bash
# berberis.unit_tail_split: stage the current test binary and run the device
# suite by default, with the production switches, and with production plus
# unit_tail_split; then the kernels (p14-bench.sh) and insnmix with and without
# the switch on the candidate library. Runs on the dev box from ~/aosp-la64
# while the device is idle; the deployed library is not touched.
set -u
cd ~/aosp-la64
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
T=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
echo "test binary $(sha256sum $T | cut -c1-8)"
scp -q $T la64-root:/root/berberis-la64-tests-tail
ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-tail && chmod 0755 /data/local/tmp/berberis-la64-tests-tail' < /root/berberis-la64-tests-tail && rm /root/berberis-la64-tests-tail"
PROD="BERBERIS_TEST_HOME_VALUES=1 BERBERIS_HOME_VALUES=1 BERBERIS_TEST_HOME_RESIDENCY=1 BERBERIS_HOME_RESIDENCY=1 BERBERIS_TEST_CALL_RETURN_FREQUENCY=1 BERBERIS_CALL_RETURN_FREQUENCY=1 BERBERIS_TEST_DATA_RECOVERY=1 BERBERIS_DATA_RECOVERY=1"
for mode in ${MODES:-default production split}; do
    case $mode in
    default) env="" ;;
    production) env="$PROD" ;;
    split) env="$PROD BERBERIS_TEST_UNIT_TAIL_SPLIT=1 BERBERIS_UNIT_TAIL_SPLIT=1" ;;
    esac
    ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp && $env ./berberis-la64-tests-tail > /data/local/tmp/tail-suite-$mode.txt 2>&1'"
    summary=$(ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  (PASSED|FAILED) \" /data/local/tmp/tail-suite-$mode.txt | tail -2'")
    echo "suite $mode: $summary"
    ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  FAILED  .\" /data/local/tmp/tail-suite-$mode.txt | head -20'"
done
[ -n "${SKIP_BENCH:-}" ] && { echo done; exit 0; }
P="BERBERIS_HOME_VALUES=1,BERBERIS_HOME_RESIDENCY=1,BERBERIS_CALL_RETURN_FREQUENCY=1"
NAME=tail-20261127 CONFIGS="prod:$P split:$P,BERBERIS_UNIT_TAIL_SPLIT=1" \
    bash lineage-waydroid-loongarch64/tests/p14-20261121/p14-bench.sh > logs/sparse-aot-20261127/kernels.txt 2>&1
grep -E "candidate|broker|exit=" logs/sparse-aot-20261127/kernels.txt
for b in contract vector scalar; do
    python3 logs/fp-overhead-20261113/summarize_bench.py logs/p14-20261121/tail-20261127/bench-$b fj-prod |
        tee logs/sparse-aot-20261127/kernels-$b.txt
done
NAME=tail CONFIGS="prod:$P split:$P,BERBERIS_UNIT_TAIL_SPLIT=1" \
    bash lineage-waydroid-loongarch64/tests/insnmix-20261124/insnmix-bench.sh > logs/sparse-aot-20261127/insnmix.txt 2>&1
tail -32 logs/sparse-aot-20261127/insnmix.txt
echo done
