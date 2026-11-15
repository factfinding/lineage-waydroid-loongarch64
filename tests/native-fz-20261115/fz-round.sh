#!/bin/bash
# berberis.native_fz round: device suites, then the full tier (FZ clear in the
# kernels) for the three builds with the AOT broker and workers paused.
cd ~/aosp-la64
L=logs/native-fz-20261115
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
PROD="BERBERIS_UNIFIED_NATIVE=1 BERBERIS_NATIVE_FP=1 BERBERIS_LAZY_FPSR=1 BERBERIS_HOST_MASK_CACHE=1"
PROD="$PROD BERBERIS_FP_RESULT_INSERT=1 BERBERIS_FPCR_FLAG=1 BERBERIS_LBT_ACROSS_FP=1"
PROD="$PROD BERBERIS_FP_SPECIAL_FALLBACK=1 BERBERIS_SPILL_SLOT_COALESCING=1 BERBERIS_CALLEE_SAVED_GPRS=1"
PROD="$PROD BERBERIS_LOOP_FREQUENCY_ALLOCATION=1 BERBERIS_GEORGE_COALESCING=1 BERBERIS_SINK_PURE_NODES=1"
PROD="$PROD BERBERIS_EAGER_FP_ENVIRONMENT=1 BERBERIS_REGION_TAILS=1 BERBERIS_BITWISE_FP_SKIP_FCSR=1"
PROD="$PROD BERBERIS_CHAINED_FP_MODE=1 BERBERIS_DEFERRED_FPSR_FLAGS=1"
RUNTIME="NativeFpTest.*:FpsrFlagsTest*:CallInlining*:Arm64ExecuteGuest*:HotProfile*:PersistentCodeCache*"
$SSH la64-root "waydroid container unfreeze; timeout 20 $LXC /system/bin/settings put system screen_off_timeout 1800000; timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP" > /dev/null 2>&1
# The container freezes whenever the screen is off: wait until it runs.
for i in $(seq 1 12); do
    $SSH la64-root "waydroid status" 2>/dev/null | grep -q "Container:.*RUNNING" && break
    $SSH la64-root "waydroid container unfreeze; timeout 20 $LXC /system/bin/settings put system screen_off_timeout 1800000; timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP" > /dev/null 2>&1
    sleep 5
done
$SSH la64-root "waydroid status" | grep Container
export BIN=$L/fz/berberis_runtime_arm64_loongarch64_tests
bash logs/aot-idle-20261115/run-device-test.sh $L/test-default.log
TEST_ENV="$PROD BERBERIS_NATIVE_FZ=1" \
    bash logs/aot-idle-20261115/run-device-test.sh $L/test-fz-env.log --gtest_filter="$RUNTIME"
grep -H "^\[  FAILED  \] [A-Z]" $L/test-default.log $L/test-fz-env.log | grep -v "(" | sort -u
grep -h "FPSR_FLAGS\|NATIVE_FZ" $L/test-default.log $L/test-fz-env.log
if grep -q "^\[  FAILED  \] [A-Z]" $L/test-default.log $L/test-fz-env.log; then echo "tests failed, no bench"; exit 1; fi
pids=$($SSH la64-root "pgrep -f '^/system/bin/berberis_aot' | tr '\n' ' '")
echo "pausing AOT: $pids"
resume() { $SSH la64-root "kill -CONT $pids 2>/dev/null"; $SSH la64-root "$LXC /system/bin/settings put system screen_off_timeout 60000"; }
trap resume EXIT
$SSH la64-root "kill -STOP $pids"
act0=$($SSH la64-root "$LXC /system/bin/dumpsys power" | grep -m1 mLastUserActivityTime)
for b in contract vector scalar; do
    python3 lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py \
        --build benchmark-workspace/build-$b --output $L/fz-$b --rounds 3 --perf-stat \
        --variants native cur7 fz0 fz1 > $L/fz-$b.log 2>&1
    echo "$b exit=$?"
    python3 logs/fp-overhead-20261113/summarize_bench.py $L/fz-$b fz0 > $L/fz-$b-summary.txt 2>&1
    dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $L/fz-$b/metadata.json)
    case "$dir" in
    /data/local/tmp/native-translation-bench-*) $SSH la64-root "$LXC /system/bin/rm -rf $dir" ;;
    esac
done
act1=$($SSH la64-root "$LXC /system/bin/dumpsys power" | grep -m1 mLastUserActivityTime)
echo "user activity before: $act0"
echo "user activity after:  $act1"
echo done
