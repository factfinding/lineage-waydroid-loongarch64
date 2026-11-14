#!/bin/bash
# Follows tb-round.sh: device suites and the full tier for the tb2 library
# (region tails limited to loop-free code, plus bitwise-only FP regions
# without FCSR), staged in tg-tb2. Runs on the dev box from ~/aosp-la64.
set -u
cd ~/aosp-la64
L=logs/calls-20261114
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
while ! grep -q "^done" $L/tb-round.out 2>/dev/null; do sleep 30; done
top=$(ssh la64-root "$LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout 1800000; timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP"
BIN=$L/tb2/berberis_runtime_arm64_loongarch64_tests \
    logs/loopfreq-20261114/run-device-test.sh $L/test-tb2-default.log
BIN=$L/tb2-flipped/berberis_runtime_arm64_loongarch64_tests \
    TEST_ENV="BERBERIS_REGION_TAILS=1 BERBERIS_BITWISE_FP_SKIP_FCSR=1" \
    logs/loopfreq-20261114/run-device-test.sh $L/test-tb2-flipped.log
grep "^\[  FAILED  \] [A-Z]" $L/test-tb2-default.log $L/test-tb2-flipped.log | sort -u
scp -q $L/tb2/libberberis_arm64.so la64-root:/root/tg-tb2.so
ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/tg-tb2 && cat > /data/local/tmp/tg-tb2/libberberis_arm64.so && chmod 0644 /data/local/tmp/tg-tb2/libberberis_arm64.so' < /root/tg-tb2.so && rm /root/tg-tb2.so"
ssh la64-root "$LXC /system/bin/sha256sum /data/local/tmp/tg-tb2/libberberis_arm64.so"
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on-tb2.log 2>&1
for b in contract vector scalar; do
    python3 lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py \
        --build benchmark-workspace/build-$b --output $L/tb2-$b --rounds 3 --perf-stat \
        --variants native t2base t2tails t2both > $L/tb2-$b.log 2>&1
    echo "$b exit=$?"
    python3 logs/fp-overhead-20261113/summarize_bench.py $L/tb2-$b t2base > $L/tb2-$b-summary.txt 2>&1
    dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $L/tb2-$b/metadata.json)
    case "$dir" in
    /data/local/tmp/native-translation-bench-*) ssh la64-root "$LXC /system/bin/rm -rf $dir" ;;
    esac
done
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off-tb2.log 2>&1
ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout 60000"
echo "screen_off_timeout restored=$(ssh la64-root "$LXC /system/bin/settings get system screen_off_timeout")"
echo done
