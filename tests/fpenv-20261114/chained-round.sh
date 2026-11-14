#!/bin/bash
# berberis.chained_fp_mode round: focused tests, device suites with the switch
# off and on, then the full tier. Runs on the dev box from ~/aosp-la64.
set -u
cd ~/aosp-la64
L=logs/fpenv-20261114
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
# The container freezes whenever the screen is off: thaw it, raise the
# screen timeout and wake it in one go, then wait until it runs.
ssh la64-root "waydroid container unfreeze; timeout 20 $LXC /system/bin/settings put system screen_off_timeout 1800000; timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP" > /dev/null 2>&1
for i in $(seq 1 12); do
    ssh la64-root "waydroid status" 2>/dev/null | grep -q "Container:.*RUNNING" && break
    ssh la64-root "waydroid container unfreeze; timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP" > /dev/null 2>&1
    sleep 5
done
top=$(ssh la64-root "timeout 30 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"
   ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout 60000"; echo done; exit 0 ;;
esac
BIN=$L/chained/berberis_runtime_arm64_loongarch64_tests \
    logs/loopfreq-20261114/run-device-test.sh $L/test-chained2-focus.log \
    "--gtest_filter=NativeFpTest.*:UnifiedNativeTest.FloatingPoint*:UnifiedNativeTest.EveryHalf*"
BIN=$L/chained/berberis_runtime_arm64_loongarch64_tests \
    logs/loopfreq-20261114/run-device-test.sh $L/test-chained2-default.log
BIN=$L/chained-flipped/berberis_runtime_arm64_loongarch64_tests TEST_ENV="BERBERIS_CHAINED_FP_MODE=1" \
    logs/loopfreq-20261114/run-device-test.sh $L/test-chained2-flipped.log
grep "^\[  FAILED  \] [A-Z]" $L/test-chained2-focus.log $L/test-chained2-default.log $L/test-chained2-flipped.log | sort -u
scp -q $L/chained/libberberis_arm64.so la64-root:/root/tg-chained.so
ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/tg-chained && cat > /data/local/tmp/tg-chained/libberberis_arm64.so && chmod 0644 /data/local/tmp/tg-chained/libberberis_arm64.so' < /root/tg-chained.so && rm /root/tg-chained.so"
ssh la64-root "$LXC /system/bin/sha256sum /data/local/tmp/tg-chained/libberberis_arm64.so"
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on-chained.log 2>&1
for b in contract vector scalar; do
    python3 lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py \
        --build benchmark-workspace/build-$b --output $L/chained-$b --rounds 3 --perf-stat \
        --variants native cur5 cfbase cfon > $L/chained-$b.log 2>&1
    echo "$b exit=$?"
    python3 logs/fp-overhead-20261113/summarize_bench.py $L/chained-$b cfbase > $L/chained-$b-summary.txt 2>&1
    dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $L/chained-$b/metadata.json)
    case "$dir" in
    /data/local/tmp/native-translation-bench-*) ssh la64-root "$LXC /system/bin/rm -rf $dir" ;;
    esac
done
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off-chained.log 2>&1
ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout 60000"
echo "screen_off_timeout restored=$(ssh la64-root "$LXC /system/bin/settings get system screen_off_timeout")"
echo done
