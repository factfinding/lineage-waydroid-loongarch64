#!/bin/bash
# After chained-round2.sh: run the chained-on test build with the host FCSR
# mode leak listener to name the test that leaves a non-default mode.
set -u
cd ~/aosp-la64
L=logs/fpenv-20261114
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
while ! grep -q "^done" $L/chained-round2.out 2>/dev/null; do sleep 20; done
ssh la64-root "waydroid container unfreeze; timeout 20 $LXC /system/bin/settings put system screen_off_timeout 1800000; timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP" > /dev/null 2>&1
BIN=$L/chained-flipped-listener/berberis_runtime_arm64_loongarch64_tests TEST_ENV="BERBERIS_CHAINED_FP_MODE=1" \
    logs/loopfreq-20261114/run-device-test.sh $L/test-chained-leak.log
grep -E "HOST_FCSR_MODE_LEAK" $L/test-chained-leak.log | head -20
grep "^\[  FAILED  \] [A-Z]" $L/test-chained-leak.log | grep -v "(" | sort -u
ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout 60000"
echo done
