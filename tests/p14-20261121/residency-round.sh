#!/bin/bash
# berberis.home_residency round: the device suite by default, with residency
# alone, with home values and residency, and with data recovery as well; if
# all pass, the P1.4 kernels with the base, home and hr (home values and
# residency) configurations. Runs on the dev box from ~/aosp-la64.
set -u
cd ~/aosp-la64
L=logs/p14-20261121
mkdir -p $L
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
HV="BERBERIS_TEST_HOME_VALUES=1 BERBERIS_HOME_VALUES=1"
HR="BERBERIS_TEST_HOME_RESIDENCY=1 BERBERIS_HOME_RESIDENCY=1"
DR="BERBERIS_TEST_DATA_RECOVERY=1 BERBERIS_DATA_RECOVERY=1"
failed=0
for mode in default residency hr hr-recovery; do
    case $mode in
    default) env="" ;;
    residency) env="$HR" ;;
    hr) env="$HV $HR" ;;
    hr-recovery) env="$HV $HR $DR" ;;
    esac
    ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp && $env ./berberis-la64-tests-home > /data/local/tmp/residency-suite-$mode.txt 2>&1'"
    summary=$(ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  (PASSED|FAILED) \" /data/local/tmp/residency-suite-$mode.txt | tail -2'")
    echo "suite $mode: $summary"
    ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  FAILED  .\" /data/local/tmp/residency-suite-$mode.txt | head -20'"
    case "$summary" in *FAILED*) failed=1 ;; esac
    case "$summary" in *PASSED*) ;; *) failed=1 ;; esac
done
if [ $failed = 1 ]; then
    echo "suite failures: not benchmarking"
    echo done
    exit 0
fi
NAME=${NAME:-residency} \
    CONFIGS="base home:BERBERIS_HOME_VALUES=1 hr:BERBERIS_HOME_VALUES=1,BERBERIS_HOME_RESIDENCY=1" \
    bash lineage-waydroid-loongarch64/tests/p14-20261121/p14-bench.sh
