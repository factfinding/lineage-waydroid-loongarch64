#!/bin/bash
# Rerun the scalar build of the deferred-flags round with the AOT broker and
# workers paused (SIGSTOP, resumed on exit): a busy worker on an SMT sibling
# slowed whole variants by up to 25% with unchanged instruction counts.
cd ~/aosp-la64
L=logs/fpsr-defer-20261115
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
$SSH la64-root "waydroid container unfreeze; timeout 20 $LXC /system/bin/settings put system screen_off_timeout 1800000; timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP" > /dev/null 2>&1
top=$($SSH la64-root "timeout 30 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
echo "top: $top"
pids=$($SSH la64-root "pgrep -f '^/system/bin/berberis_aot' | tr '\n' ' '")
echo "pausing AOT: $pids"
resume() { $SSH la64-root "kill -CONT $pids 2>/dev/null; ps -o pid,stat,args -p ${pids// /,} | tail -n +2"; }
trap resume EXIT
$SSH la64-root "kill -STOP $pids"
act0=$($SSH la64-root "$LXC /system/bin/dumpsys power" | grep -m1 mLastUserActivityTime)
python3 lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py \
    --build benchmark-workspace/build-scalar --output $L/defer2-scalar --rounds 3 --perf-stat \
    --variants native cur6 dfbase dfon > $L/defer2-scalar.log 2>&1
echo "scalar exit=$?"
python3 logs/fp-overhead-20261113/summarize_bench.py $L/defer2-scalar dfbase > $L/defer2-scalar-summary.txt 2>&1
dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $L/defer2-scalar/metadata.json)
case "$dir" in
/data/local/tmp/native-translation-bench-*) $SSH la64-root "$LXC /system/bin/rm -rf $dir" ;;
esac
act1=$($SSH la64-root "$LXC /system/bin/dumpsys power" | grep -m1 mLastUserActivityTime)
echo "user activity before: $act0"
echo "user activity after:  $act1"
$SSH la64-root "$LXC /system/bin/settings put system screen_off_timeout 60000"
echo done
