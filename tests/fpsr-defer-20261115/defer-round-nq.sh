#!/bin/bash
# berberis.deferred_fpsr_flags round: full tier (14 workloads x 3 rounds) for
# the contract, vector and scalar builds, candidate library staged in
# /data/local/tmp/tg-defer. Runs on the dev box from ~/aosp-la64.
set -u
cd ~/aosp-la64
L=logs/fpsr-defer-20261115
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
# The container freezes whenever the screen is off: thaw it, raise the
# screen timeout and wake it in one go, then wait until it runs.
$SSH la64-root "waydroid container unfreeze; timeout 20 $LXC /system/bin/settings put system screen_off_timeout 1800000; timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP" > /dev/null 2>&1
for i in $(seq 1 12); do
    $SSH la64-root "waydroid status" 2>/dev/null | grep -q "Container:.*RUNNING" && break
    $SSH la64-root "waydroid container unfreeze; timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP" > /dev/null 2>&1
    sleep 5
done
top=$($SSH la64-root "timeout 30 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*|*com.primatelabs.geekbench.BenchmarkDocumentActivity*) ;;
*) echo "device in use, not running: $top"
   $SSH la64-root "$LXC /system/bin/settings put system screen_off_timeout 60000"; echo done; exit 0 ;;
esac
for attempt in 1 2 3; do
    scp -q -o ServerAliveInterval=15 $L/defer/libberberis_arm64.so la64-root:/root/tg-defer.so
    $SSH la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/tg-defer && cat > /data/local/tmp/tg-defer/libberberis_arm64.so && chmod 0644 /data/local/tmp/tg-defer/libberberis_arm64.so' < /root/tg-defer.so && rm /root/tg-defer.so"
    have=$($SSH la64-root "$LXC /system/bin/sha256sum /data/local/tmp/tg-defer/libberberis_arm64.so" | cut -c1-64)
    [ "$have" = "$(sha256sum $L/defer/libberberis_arm64.so | cut -c1-64)" ] && break
    echo "staged library mismatch (attempt $attempt)"
    [ $attempt = 3 ] && exit 2
done
echo "staged ${have:0:16}"
echo "no quiet.sh: user apps left running (top: $top)"; act0=$($SSH la64-root "$LXC /system/bin/dumpsys power" | grep -m1 mLastUserActivityTime)
for b in contract vector scalar; do
    python3 lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py \
        --build benchmark-workspace/build-$b --output $L/defer-$b --rounds 3 --perf-stat \
        --variants native cur6 dfbase dfon > $L/defer-$b.log 2>&1
    echo "$b exit=$?"
    python3 logs/fp-overhead-20261113/summarize_bench.py $L/defer-$b dfbase > $L/defer-$b-summary.txt 2>&1
    dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $L/defer-$b/metadata.json)
    case "$dir" in
    /data/local/tmp/native-translation-bench-*) $SSH la64-root "$LXC /system/bin/rm -rf $dir" ;;
    esac
done
act1=$($SSH la64-root "$LXC /system/bin/dumpsys power" | grep -m1 mLastUserActivityTime); echo "user activity before: $act0"; echo "user activity after:  $act1"
$SSH la64-root "$LXC /system/bin/settings put system screen_off_timeout 60000"
echo "screen_off_timeout restored=$($SSH la64-root "$LXC /system/bin/settings get system screen_off_timeout")"
echo done
