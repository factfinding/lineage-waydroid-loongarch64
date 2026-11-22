#!/bin/bash
# berberis.call_return_frequency round: stage the current test binary, run
# the device suite by default, with the switch alone, with home values,
# residency and the switch, and with data recovery as well; if all pass, the
# P1.4 kernels with base, hr (home values and residency), hc (home values and
# the switch) and hrc (all three). Runs on the dev box from ~/aosp-la64 while
# the device is idle.
set -u
cd ~/aosp-la64
L=logs/p14-20261121
mkdir -p $L
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
T=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
echo "test binary $(sha256sum $T | cut -c1-8)"
scp -q $T la64-root:/root/berberis-la64-tests-crf
ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-crf && chmod 0755 /data/local/tmp/berberis-la64-tests-crf' < /root/berberis-la64-tests-crf && rm /root/berberis-la64-tests-crf"
HV="BERBERIS_TEST_HOME_VALUES=1 BERBERIS_HOME_VALUES=1"
HR="BERBERIS_TEST_HOME_RESIDENCY=1 BERBERIS_HOME_RESIDENCY=1"
CR="BERBERIS_TEST_CALL_RETURN_FREQUENCY=1 BERBERIS_CALL_RETURN_FREQUENCY=1"
DR="BERBERIS_TEST_DATA_RECOVERY=1 BERBERIS_DATA_RECOVERY=1"
failed=0
for mode in default callret hrc hrc-recovery; do
    case $mode in
    default) env="" ;;
    callret) env="$CR" ;;
    hrc) env="$HV $HR $CR" ;;
    hrc-recovery) env="$HV $HR $CR $DR" ;;
    esac
    ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp && $env ./berberis-la64-tests-crf > /data/local/tmp/callret-suite-$mode.txt 2>&1'"
    summary=$(ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  (PASSED|FAILED) \" /data/local/tmp/callret-suite-$mode.txt | tail -2'")
    echo "suite $mode: $summary"
    ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  FAILED  .\" /data/local/tmp/callret-suite-$mode.txt | head -20'"
    case "$summary" in *FAILED*) failed=1 ;; esac
    case "$summary" in *PASSED*) ;; *) failed=1 ;; esac
done
if [ $failed = 1 ]; then
    echo "suite failures: not benchmarking"
    echo done
    exit 0
fi
V=BERBERIS_HOME_VALUES=1
R=BERBERIS_HOME_RESIDENCY=1
C=BERBERIS_CALL_RETURN_FREQUENCY=1
NAME=${NAME:-callret} CONFIGS=${CONFIGS:-"base hr:$V,$R hc:$V,$C hrc:$V,$R,$C"} \
    bash lineage-waydroid-loongarch64/tests/p14-20261121/p14-bench.sh
