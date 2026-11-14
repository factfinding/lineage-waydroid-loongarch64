#!/bin/bash
# Reruns the round-two contract build (its first attempt died on a transient
# wakeup failure) after round2-bench.sh finishes. Refuses to quiet the device
# if anything but the launcher is in front: the user may be using it.
set -u
cd ~/aosp-la64
L=logs/loopfreq-20261114
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
while ! grep -q "^done" $L/round2.out 2>/dev/null; do sleep 30; done
top=$(ssh la64-root "$LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not rerunning: $top"; echo done; exit 0 ;;
esac
[ -d $L/r2-contract ] && mv $L/r2-contract $L/r2-contract-failed && mv $L/r2-contract.log $L/r2-contract-failed.log
(while ! grep -q "^done" $L/rerun.out 2>/dev/null; do
    ssh la64-root "timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP" > /dev/null 2>&1
    sleep 60
done) &
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on-3.log 2>&1
python3 lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py \
    --build benchmark-workspace/build-contract --output $L/r2-contract --rounds 3 --perf-stat \
    --variants native lf4base lf4eager lf4r21 lf4r21e lf4nolf lf4nog lf4nosink > $L/r2-contract.log 2>&1
echo "contract exit=$?"
python3 logs/fp-overhead-20261113/summarize_bench.py $L/r2-contract lf4base > $L/r2-contract-summary.txt 2>&1
dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $L/r2-contract/metadata.json)
case "$dir" in
/data/local/tmp/native-translation-bench-*) ssh la64-root "$LXC /system/bin/rm -rf $dir" ;;
esac
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off-3.log 2>&1
echo done
