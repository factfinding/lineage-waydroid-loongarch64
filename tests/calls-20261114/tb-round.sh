#!/bin/bash
# Follows tails-round.sh: reproduce the four LoongArch64RuntimeLibraryTest
# failures of the region-tails test build, then device suites and the full
# tier for the region-tails + bitwise-FP library (tg-tb). Runs on the dev box.
set -u
cd ~/aosp-la64
L=logs/calls-20261114
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
while ! grep -q "^done" $L/tails-round.out 2>/dev/null; do sleep 30; done
top=$(ssh la64-root "$LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout 1800000; timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP"
F=--gtest_filter=LoongArch64RuntimeLibraryTest.*
BIN=$L/tails-flipped/berberis_runtime_arm64_loongarch64_tests TEST_ENV="BERBERIS_REGION_TAILS=1" \
    logs/loopfreq-20261114/run-device-test.sh $L/repro-flipped-env1.log $F
BIN=$L/tails-flipped/berberis_runtime_arm64_loongarch64_tests TEST_ENV="BERBERIS_REGION_TAILS=0" \
    logs/loopfreq-20261114/run-device-test.sh $L/repro-flipped-env0.log $F
BIN=$L/tails/berberis_runtime_arm64_loongarch64_tests TEST_ENV="BERBERIS_REGION_TAILS=1" \
    logs/loopfreq-20261114/run-device-test.sh $L/repro-default-env1.log $F
BIN=$L/tb/berberis_runtime_arm64_loongarch64_tests \
    logs/loopfreq-20261114/run-device-test.sh $L/test-tb-default.log
BIN=$L/tb-flipped/berberis_runtime_arm64_loongarch64_tests \
    TEST_ENV="BERBERIS_REGION_TAILS=1 BERBERIS_BITWISE_FP_SKIP_FCSR=1" \
    logs/loopfreq-20261114/run-device-test.sh $L/test-tb-flipped.log
grep "^\[  FAILED  \] [A-Z]" $L/repro-*.log $L/test-tb-default.log $L/test-tb-flipped.log | sort -u
scp -q $L/tb/libberberis_arm64.so la64-root:/root/tg-tb.so
ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/tg-tb && cat > /data/local/tmp/tg-tb/libberberis_arm64.so && chmod 0644 /data/local/tmp/tg-tb/libberberis_arm64.so' < /root/tg-tb.so && rm /root/tg-tb.so"
ssh la64-root "$LXC /system/bin/sha256sum /data/local/tmp/tg-tb/libberberis_arm64.so"
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on-tb.log 2>&1
for b in contract vector scalar; do
    python3 lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py \
        --build benchmark-workspace/build-$b --output $L/tb-$b --rounds 3 --perf-stat \
        --variants native tbbase tbbit tbboth > $L/tb-$b.log 2>&1
    echo "$b exit=$?"
    python3 logs/fp-overhead-20261113/summarize_bench.py $L/tb-$b tbbase > $L/tb-$b-summary.txt 2>&1
    dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $L/tb-$b/metadata.json)
    case "$dir" in
    /data/local/tmp/native-translation-bench-*) ssh la64-root "$LXC /system/bin/rm -rf $dir" ;;
    esac
done
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off-tb.log 2>&1
ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout 60000"
echo "screen_off_timeout restored=$(ssh la64-root "$LXC /system/bin/settings get system screen_off_timeout")"
echo done
