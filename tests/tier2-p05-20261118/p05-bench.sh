#!/bin/bash
# Second-tier P0.5: device tests for berberis.wide_hot_regions, then kernel
# suites (3 builds, 3 rounds) with the switch off (w0) and on (w1), the
# conversion switches on in both, then one diagnostics round per build and
# variant for compile statistics from logcat. Runs on the dev box from
# ~/aosp-la64. Only when the device is idle.
set -u
cd ~/aosp-la64
L=logs/tier2-p05-20261118
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
B=lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py
state=$(ssh la64-root "lxc-info -P /var/lib/waydroid/lxc -n waydroid -s" | awk '{print $2}')
if [ "$state" != RUNNING ]; then echo "container $state, not running"; echo done; exit 0; fi
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
bash $L/run-device-test.sh $L/wide-test.log --gtest_filter='UnifiedNativeTest.WideHotRegions*:UnifiedNativeTest.RegionTails*:NativeFpTest.DisabledByDefault*'
bash $L/run-device-test.sh $L/full.log > /dev/null 2>&1
grep -E "tests from .* ran|^\[  PASSED|^\[  FAILED" $L/full.log | head -5
lib=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so
cp $lib $L/libberberis_arm64.so
echo "candidate $(sha256sum $L/libberberis_arm64.so | cut -c1-8)"
scp -q $L/libberberis_arm64.so la64-root:/root/tg-p05.so
ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/tg-p05 && cat > /data/local/tmp/tg-p05/libberberis_arm64.so && chmod 0644 /data/local/tmp/tg-p05/libberberis_arm64.so' < /root/tg-p05.so && rm /root/tg-p05.so"
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on.log 2>&1
cleanup() {
    dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $1/metadata.json 2>/dev/null)
    case "$dir" in
    /data/local/tmp/native-translation-bench-*) ssh la64-root "$LXC /system/bin/rm -rf $dir" ;;
    esac
}
for b in contract vector scalar; do
    python3 $B --build benchmark-workspace/build-$b --output $L/bench-$b --rounds 3 --perf-stat \
        --variants native w0 w1 > $L/bench-$b.log 2>&1
    echo "$b exit=$?"
    python3 logs/fp-overhead-20261113/summarize_bench.py $L/bench-$b w0 > $L/bench-$b-summary.txt 2>&1
    cleanup $L/bench-$b
done
for b in contract vector scalar; do
    for v in w0prof w1prof; do
        ssh la64-root "$LXC /system/bin/logcat -c"
        python3 $B --build benchmark-workspace/build-$b --output $L/prof-$b-$v --rounds 1 \
            --variants native $v > $L/prof-$b-$v.log 2>&1
        echo "prof $b $v exit=$?"
        ssh la64-root "$LXC /system/bin/logcat -d" | grep -E "compile-(stats|hist)|gear-up #" > $L/prof-$b-$v-logcat.txt
        cleanup $L/prof-$b-$v
    done
done
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off.log 2>&1
cat $L/bench-contract-summary.txt $L/bench-vector-summary.txt $L/bench-scalar-summary.txt
wc -l $L/prof-*-logcat.txt
echo done
