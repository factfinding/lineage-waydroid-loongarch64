#!/bin/bash
# Full tier for the 2026-11-14 loop-frequency round: three builds x 14 cases
# x 3 rounds, perf stat, six variants. Candidate library staged in the
# container's /data/local/tmp/tg-lf. Runs on the dev box from ~/aosp-la64.
set -u
cd ~/aosp-la64
L=logs/loopfreq-20261114
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on.log 2>&1
for b in contract vector scalar; do
    python3 lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py \
        --build benchmark-workspace/build-$b --output $L/full-$b --rounds 3 --perf-stat \
        --variants native cur3 lfbase lfsink lfall lfall21 > $L/full-$b.log 2>&1
    echo "$b exit=$?"
    python3 logs/fp-overhead-20261113/summarize_bench.py $L/full-$b lfbase > $L/full-$b-summary.txt 2>&1
    # Staged executables are private to this run; do not let them pile up.
    dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $L/full-$b/metadata.json)
    case "$dir" in
    /data/local/tmp/native-translation-bench-*) ssh la64-root "$LXC /system/bin/rm -rf $dir" ;;
    esac
done
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off.log 2>&1
echo done
