#!/bin/bash
# berberis.resident_registers: stage the current test binary and run the
# device suite by default and with the production switches. Runs on the dev
# box from ~/aosp-la64 while the device is idle.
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
scp -q $T la64-root:/root/berberis-la64-tests-resident
ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-resident && chmod 0755 /data/local/tmp/berberis-la64-tests-resident' < /root/berberis-la64-tests-resident && rm /root/berberis-la64-tests-resident"
PROD="BERBERIS_TEST_HOME_VALUES=1 BERBERIS_HOME_VALUES=1 BERBERIS_TEST_HOME_RESIDENCY=1 BERBERIS_HOME_RESIDENCY=1 BERBERIS_TEST_CALL_RETURN_FREQUENCY=1 BERBERIS_CALL_RETURN_FREQUENCY=1 BERBERIS_TEST_DATA_RECOVERY=1 BERBERIS_DATA_RECOVERY=1"
for mode in ${MODES:-default production resident}; do
    case $mode in
    default) env="" ;;
    production) env="$PROD" ;;
    resident) env="$PROD BERBERIS_TEST_RESIDENT_REGISTERS=1 BERBERIS_RESIDENT_REGISTERS=1" ;;
    esac
    ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp && $env ./berberis-la64-tests-resident > /data/local/tmp/resident-suite-$mode.txt 2>&1'"
    summary=$(ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  (PASSED|FAILED) \" /data/local/tmp/resident-suite-$mode.txt | tail -2'")
    echo "suite $mode: $summary"
    ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  FAILED  .\" /data/local/tmp/resident-suite-$mode.txt | head -20'"
done
echo done
