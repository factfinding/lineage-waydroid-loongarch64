#!/bin/bash
# Call return points as AOT unit entries: stage the current test binary, run
# the device suite by default and with the production code generation
# (home values, residency, call return frequencies, data recovery), then the
# P1.4 kernels with base and hrc. Runs on the dev box from ~/aosp-la64 while
# the device is idle.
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
scp -q $T la64-root:/root/berberis-la64-tests-entries
ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-entries && chmod 0755 /data/local/tmp/berberis-la64-tests-entries' < /root/berberis-la64-tests-entries && rm /root/berberis-la64-tests-entries"
HV="BERBERIS_TEST_HOME_VALUES=1 BERBERIS_HOME_VALUES=1"
HR="BERBERIS_TEST_HOME_RESIDENCY=1 BERBERIS_HOME_RESIDENCY=1"
CR="BERBERIS_TEST_CALL_RETURN_FREQUENCY=1 BERBERIS_CALL_RETURN_FREQUENCY=1"
DR="BERBERIS_TEST_DATA_RECOVERY=1 BERBERIS_DATA_RECOVERY=1"
failed=0
for mode in default production; do
    case $mode in
    default) env="" ;;
    production) env="$HV $HR $CR $DR" ;;
    esac
    ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp && $env ./berberis-la64-tests-entries > /data/local/tmp/entries-suite-$mode.txt 2>&1'"
    summary=$(ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  (PASSED|FAILED) \" /data/local/tmp/entries-suite-$mode.txt | tail -2'")
    echo "suite $mode: $summary"
    ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  FAILED  .\" /data/local/tmp/entries-suite-$mode.txt | head -20'"
    case "$summary" in *FAILED*) failed=1 ;; esac
    case "$summary" in *PASSED*) ;; *) failed=1 ;; esac
done
if [ $failed = 1 ]; then
    echo "suite failures: not benchmarking"
    echo done
    exit 0
fi
NAME=${NAME:-entries} \
    CONFIGS="base hrc:BERBERIS_HOME_VALUES=1,BERBERIS_HOME_RESIDENCY=1,BERBERIS_CALL_RETURN_FREQUENCY=1" \
    bash lineage-waydroid-loongarch64/tests/p14-20261121/p14-bench.sh
