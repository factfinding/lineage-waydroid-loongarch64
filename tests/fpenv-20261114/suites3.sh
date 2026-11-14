#!/bin/bash
# Full device suites for the fixed chained-FP-mode build: default and on.
set -u
cd ~/aosp-la64
L=logs/fpenv-20261114
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
ssh la64-root "waydroid container unfreeze; timeout 20 $LXC /system/bin/settings put system screen_off_timeout 1800000; timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP" > /dev/null 2>&1
BIN=$L/chained3/berberis_runtime_arm64_loongarch64_tests \
    logs/loopfreq-20261114/run-device-test.sh $L/test-chained3-default.log
BIN=$L/chained3-flipped/berberis_runtime_arm64_loongarch64_tests TEST_ENV="BERBERIS_CHAINED_FP_MODE=1" \
    logs/loopfreq-20261114/run-device-test.sh $L/test-chained3-flipped.log
grep -h "HOST_FCSR_MODE_LEAK" $L/test-chained3-default.log $L/test-chained3-flipped.log | head
grep "^\[  FAILED  \] [A-Z]" $L/test-chained3-default.log $L/test-chained3-flipped.log | grep -v "(" | sort -u
ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout 60000"
echo done
