#!/bin/bash
# Second-tier P0 baseline: kernel suites (contract, vector, scalar; 3 rounds)
# for the installed library with production switches (cur8) and the P0
# candidate in tg-p0 with conversion switches off (p0) and on (p0conv), then
# one diagnostics round (p0prof) per build for compile statistics from
# logcat. Runs on the dev box from ~/aosp-la64. Only when the device is idle.
set -u
cd ~/aosp-la64
L=logs/tier2-p0-20261118
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
B=lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py
state=$(ssh la64-root "lxc-info -P /var/lib/waydroid/lxc -n waydroid -s" | awk '{print $2}')
if [ "$state" != RUNNING ]; then echo "container $state, not running"; echo done; exit 0; fi
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
lib=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so
cp $lib $L/libberberis_arm64.so
echo "candidate $(sha256sum $L/libberberis_arm64.so | cut -c1-8)"
scp -q $L/libberberis_arm64.so la64-root:/root/tg-p0.so
ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/tg-p0 && cat > /data/local/tmp/tg-p0/libberberis_arm64.so && chmod 0644 /data/local/tmp/tg-p0/libberberis_arm64.so' < /root/tg-p0.so && rm /root/tg-p0.so"
ssh la64-root "$LXC /system/bin/sha256sum /data/local/tmp/tg-p0/libberberis_arm64.so"
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on.log 2>&1
for b in contract vector scalar; do
    python3 $B --build benchmark-workspace/build-$b --output $L/bench-$b --rounds 3 --perf-stat \
        --variants native cur8 p0 p0conv > $L/bench-$b.log 2>&1
    echo "$b exit=$?"
    python3 logs/fp-overhead-20261113/summarize_bench.py $L/bench-$b cur8 > $L/bench-$b-summary.txt 2>&1
    dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $L/bench-$b/metadata.json)
    case "$dir" in
    /data/local/tmp/native-translation-bench-*) ssh la64-root "$LXC /system/bin/rm -rf $dir" ;;
    esac
done
for b in contract vector scalar; do
    ssh la64-root "$LXC /system/bin/logcat -c"
    python3 $B --build benchmark-workspace/build-$b --output $L/prof-$b --rounds 1 \
        --variants p0prof > $L/prof-$b.log 2>&1
    echo "prof $b exit=$?"
    ssh la64-root "$LXC /system/bin/logcat -d" | grep -E "compile-(stats|hist)" > $L/prof-$b-logcat.txt
    dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $L/prof-$b/metadata.json)
    case "$dir" in
    /data/local/tmp/native-translation-bench-*) ssh la64-root "$LXC /system/bin/rm -rf $dir" ;;
    esac
done
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off.log 2>&1
cat $L/bench-contract-summary.txt $L/bench-vector-summary.txt $L/bench-scalar-summary.txt
wc -l $L/prof-*-logcat.txt
echo done
