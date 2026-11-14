#!/bin/bash
# berberis.region_tails round (2026-11-14 evening): device suites with the
# switch off and on, then the full tier against the deployed production set.
# Runs on the dev box from ~/aosp-la64. Refuses to start if an app is in front.
set -u
cd ~/aosp-la64
L=logs/calls-20261114
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
top=$(ssh la64-root "$LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout 1800000; timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP"
BIN=$L/tails/berberis_runtime_arm64_loongarch64_tests \
    logs/loopfreq-20261114/run-device-test.sh $L/test-tails-default.log
BIN=$L/tails-flipped/berberis_runtime_arm64_loongarch64_tests TEST_ENV="BERBERIS_REGION_TAILS=1" \
    logs/loopfreq-20261114/run-device-test.sh $L/test-tails-flipped.log
grep "^\[  FAILED  \] [A-Z]" $L/test-tails-default.log $L/test-tails-flipped.log | sort -u
scp -q $L/tails/libberberis_arm64.so la64-root:/root/tg-tails.so
ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/tg-tails && cat > /data/local/tmp/tg-tails/libberberis_arm64.so && chmod 0644 /data/local/tmp/tg-tails/libberberis_arm64.so' < /root/tg-tails.so && rm /root/tg-tails.so"
ssh la64-root "$LXC /system/bin/sha256sum /data/local/tmp/tg-tails/libberberis_arm64.so"
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on-tails.log 2>&1
for b in contract vector scalar; do
    python3 lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py \
        --build benchmark-workspace/build-$b --output $L/tails-$b --rounds 3 --perf-stat \
        --variants native cur4 tlbase tltails > $L/tails-$b.log 2>&1
    echo "$b exit=$?"
    python3 logs/fp-overhead-20261113/summarize_bench.py $L/tails-$b tlbase > $L/tails-$b-summary.txt 2>&1
    dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $L/tails-$b/metadata.json)
    case "$dir" in
    /data/local/tmp/native-translation-bench-*) ssh la64-root "$LXC /system/bin/rm -rf $dir" ;;
    esac
done
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off-tails.log 2>&1
ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout 60000"
echo "screen_off_timeout restored=$(ssh la64-root "$LXC /system/bin/settings get system screen_off_timeout")"
echo done
