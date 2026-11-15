#!/bin/bash
# Device suites for berberis.deferred_fpsr_flags (2026-11-15):
#   default   - full suite, default environment
#   prod      - runtime-config tests with the 17 production switches pinned
#   deferred  - the same tests with berberis.deferred_fpsr_flags added
# Usage: suites.sh [default|prod|deferred]...  (all three by default)
set -u
cd ~/aosp-la64
L=logs/fpsr-defer-20261115
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
PROD="BERBERIS_UNIFIED_NATIVE=1 BERBERIS_NATIVE_FP=1 BERBERIS_LAZY_FPSR=1 BERBERIS_HOST_MASK_CACHE=1 \
BERBERIS_FP_RESULT_INSERT=1 BERBERIS_FPCR_FLAG=1 BERBERIS_LBT_ACROSS_FP=1 \
BERBERIS_FP_SPECIAL_FALLBACK=1 BERBERIS_SPILL_SLOT_COALESCING=1 BERBERIS_CALLEE_SAVED_GPRS=1 \
BERBERIS_LOOP_FREQUENCY_ALLOCATION=1 BERBERIS_GEORGE_COALESCING=1 BERBERIS_SINK_PURE_NODES=1 \
BERBERIS_EAGER_FP_ENVIRONMENT=1 BERBERIS_REGION_TAILS=1 BERBERIS_BITWISE_FP_SKIP_FCSR=1 \
BERBERIS_CHAINED_FP_MODE=1"
RUNTIME="FpsrFlagsTest*:Arm64ExecuteGuest*:HotProfile*:PersistentCodeCache*"
ssh -o ServerAliveInterval=15 la64-root "waydroid container unfreeze; timeout 20 $LXC /system/bin/settings put system screen_off_timeout 1800000; timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP" > /dev/null 2>&1
for suite in "${@:-default prod deferred}"; do
    for s in $suite; do
        case $s in
        default) logs/aot-idle-20261115/run-device-test.sh $L/test-default.log ;;
        prod) TEST_ENV="$PROD BERBERIS_DEFERRED_FPSR_FLAGS=0" \
                logs/aot-idle-20261115/run-device-test.sh $L/test-prod.log --gtest_filter="$RUNTIME" ;;
        deferred) TEST_ENV="$PROD BERBERIS_DEFERRED_FPSR_FLAGS=1" \
                logs/aot-idle-20261115/run-device-test.sh $L/test-deferred.log --gtest_filter="$RUNTIME" ;;
        esac
    done
done
grep -h "HOST_FCSR_MODE_LEAK" $L/test-*.log | head
grep -H "^\[  FAILED  \] [A-Z]" $L/test-*.log | grep -v "(" | sort -u
echo done
