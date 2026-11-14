#!/bin/bash
# Second pass of the 2026-11-14 loop-frequency round, on the v4 library
# (adds berberis.eager_fp_environment): device suites, then the full tier with
# an ablation of the 21-GPR configuration (contract build) and the eager
# switch (all builds). Runs on the dev box from ~/aosp-la64.
set -u
cd ~/aosp-la64
L=logs/loopfreq-20261114
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
scp -q $L/v4/libberberis_arm64.so la64-root:/root/tg-lf4-libberberis_arm64.so
ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/tg-lf4 && cat > /data/local/tmp/tg-lf4/libberberis_arm64.so && chmod 0644 /data/local/tmp/tg-lf4/libberberis_arm64.so' < /root/tg-lf4-libberberis_arm64.so && rm /root/tg-lf4-libberberis_arm64.so"
ssh la64-root "$LXC /system/bin/sha256sum /data/local/tmp/tg-lf4/libberberis_arm64.so"
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on-2.log 2>&1
for b in contract vector scalar; do
    if [ $b = contract ]; then
        variants="native lf4base lf4eager lf4r21 lf4r21e lf4nolf lf4nog lf4nosink"
    else
        variants="native lf4base lf4eager lf4r21 lf4r21e"
    fi
    python3 lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py \
        --build benchmark-workspace/build-$b --output $L/r2-$b --rounds 3 --perf-stat \
        --variants $variants > $L/r2-$b.log 2>&1
    echo "$b exit=$?"
    python3 logs/fp-overhead-20261113/summarize_bench.py $L/r2-$b lf4base > $L/r2-$b-summary.txt 2>&1
    dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $L/r2-$b/metadata.json)
    case "$dir" in
    /data/local/tmp/native-translation-bench-*) ssh la64-root "$LXC /system/bin/rm -rf $dir" ;;
    esac
done
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off-2.log 2>&1
echo done
