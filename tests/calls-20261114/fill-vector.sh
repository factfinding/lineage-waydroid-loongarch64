#!/bin/bash
# Fill the vector group's missing ControlLoops-flt case of the tb2 round.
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
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on-fill.log 2>&1
python3 lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py \
    --build benchmark-workspace/build-vector --output $L/tb2-vector-cl --rounds 3 --perf-stat \
    --cases ControlLoops-flt --variants native t2base t2tails t2both > $L/tb2-vector-cl.log 2>&1
echo "fill exit=$?"
python3 logs/fp-overhead-20261113/summarize_bench.py $L/tb2-vector-cl t2base > $L/tb2-vector-cl-summary.txt 2>&1
dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $L/tb2-vector-cl/metadata.json)
case "$dir" in
/data/local/tmp/native-translation-bench-*) ssh la64-root "$LXC /system/bin/rm -rf $dir" ;;
esac
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off-fill.log 2>&1
ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout 60000"
echo "screen_off_timeout restored=$(ssh la64-root "$LXC /system/bin/settings get system screen_off_timeout")"
echo done
