#!/bin/bash
# Reruns the scalar build of logs/p14-20261121/short-20261125 with the kernel
# cases only (the scalar build has no insnmix binary), then restores quiet mode
# and stops the test brokers as p14-bench.sh does at its end.
set -u
cd ~/aosp-la64
L=logs/p14-20261121/short-20261125
B=lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
ssh la64-root "pkill -f [b]erberis_program_runner_arm64" || true
[ -d $L/bench-scalar ] && mv $L/bench-scalar $L/bench-scalar-aborted
[ -f $L/bench-scalar.log ] && mv $L/bench-scalar.log $L/bench-scalar-aborted.log
cases=$(python3 -c "import runpy; print(' '.join(k for k in runpy.run_path('$B')['CASES'] if not k.startswith('mix-')))")
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top" ;;
esac
case "$top" in
*launcher3*)
    python3 $B --build benchmark-workspace/build-scalar --output $L/bench-scalar --rounds 3 \
        --perf-stat --cpu-mask 5 --remote-directory /data/app/p14-bench/scalar \
        --extra-variants $L/variants.json --variants native $(cat $L/variant-names.txt) \
        --cases $cases > $L/bench-scalar.log 2>&1
    echo "scalar exit=$?"
    python3 logs/fp-overhead-20261113/summarize_bench.py $L/bench-scalar fj-prod > $L/bench-scalar-summary.txt 2>&1
    for b in contract vector; do
        python3 logs/fp-overhead-20261113/summarize_bench.py $L/bench-$b fj-prod > $L/bench-$b-summary.txt 2>&1
    done
    ;;
esac
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off.log 2>&1
ssh la64-root "python3 /root/p14-broker.py stop"
cat $L/bench-scalar-summary.txt 2>/dev/null | grep -v "^mix-"
echo done
