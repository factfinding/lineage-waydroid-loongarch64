#!/bin/bash
# berberis.home_values round: the device suite by default, with home values,
# and with home values and data recovery; if all pass, the P1.4 kernels with
# the base and home configurations. Runs on the dev box from ~/aosp-la64.
set -u
cd ~/aosp-la64
L=logs/p14-20261121
mkdir -p $L
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
failed=0
for mode in default home home-recovery; do
    case $mode in
    default) env="" ;;
    home) env="BERBERIS_TEST_HOME_VALUES=1 BERBERIS_HOME_VALUES=1" ;;
    home-recovery) env="BERBERIS_TEST_HOME_VALUES=1 BERBERIS_HOME_VALUES=1 BERBERIS_TEST_DATA_RECOVERY=1 BERBERIS_DATA_RECOVERY=1" ;;
    esac
    ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp && $env ./berberis-la64-tests-home > /data/local/tmp/home-suite-$mode.txt 2>&1'"
    summary=$(ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  (PASSED|FAILED) \" /data/local/tmp/home-suite-$mode.txt | tail -2'")
    echo "suite $mode: $summary"
    ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  FAILED  .\" /data/local/tmp/home-suite-$mode.txt | head -20'"
    case "$summary" in *FAILED*) failed=1 ;; esac
    case "$summary" in *PASSED*) ;; *) failed=1 ;; esac
done
if [ $failed = 1 ]; then
    echo "suite failures: not benchmarking"
    echo done
    exit 0
fi
NAME=${NAME:-home} CONFIGS="base home:BERBERIS_HOME_VALUES=1" \
    bash lineage-waydroid-loongarch64/tests/p14-20261121/p14-bench.sh
