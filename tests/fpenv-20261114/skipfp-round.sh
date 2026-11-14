#!/bin/bash
# Upper bound for keeping FCSR in guest mode across region transitions: the
# experiment-only skip off/on on the contract build. Runs on the dev box.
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
top=$(ssh la64-root "$LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout 1800000; timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP"
scp -q $L/skipfp/libberberis_arm64.so la64-root:/root/tg-skipfp.so
ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/tg-skipfp && cat > /data/local/tmp/tg-skipfp/libberberis_arm64.so && chmod 0644 /data/local/tmp/tg-skipfp/libberberis_arm64.so' < /root/tg-skipfp.so && rm /root/tg-skipfp.so"
ssh la64-root "$LXC /system/bin/sha256sum /data/local/tmp/tg-skipfp/libberberis_arm64.so"
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on.log 2>&1
python3 lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py \
    --build benchmark-workspace/build-contract --output $L/skipfp2-contract --rounds 3 --perf-stat \
    --variants native sfbase sfskip sfmode > $L/skipfp2-contract.log 2>&1
echo "contract exit=$?"
python3 logs/fp-overhead-20261113/summarize_bench.py $L/skipfp2-contract sfbase > $L/skipfp2-contract-summary.txt 2>&1
dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $L/skipfp2-contract/metadata.json)
case "$dir" in
/data/local/tmp/native-translation-bench-*) ssh la64-root "$LXC /system/bin/rm -rf $dir" ;;
esac
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off.log 2>&1
ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout 60000"
echo "screen_off_timeout restored=$(ssh la64-root "$LXC /system/bin/settings get system screen_off_timeout")"
echo done
