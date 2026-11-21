#!/bin/bash
# Data-driven recovery: kernel suites (3 builds, 3 rounds) with recovery stubs
# (dr0) and recovery tables (dr1), production switches, cpu0 and cpu2. Waits
# up to an hour for running system AOT compiles to finish (SMT noise), and
# runs only while the launcher is in the foreground. Runs on the dev box from
# ~/aosp-la64.
set -u
cd ~/aosp-la64
L=logs/data-recovery-20261121
mkdir -p $L
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
B=lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py
running() {
    ssh la64-root "$LXC /system/bin/berberis_aot ctl status" |
        python3 -c "import json,sys; print(len(json.load(sys.stdin)['aot']['running']))"
}
for i in $(seq 1 120); do
    [ "$(running)" = 0 ] && break
    sleep 30
done
echo "aot running: $(running) at $(date +%T)"
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
lib=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so
cp $lib $L/libberberis_arm64.so
echo "candidate $(sha256sum $L/libberberis_arm64.so | cut -c1-8)"
scp -q $L/libberberis_arm64.so la64-root:/root/tg-dr.so
ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/tg-dr && cat > /data/local/tmp/tg-dr/libberberis_arm64.so && chmod 0644 /data/local/tmp/tg-dr/libberberis_arm64.so' < /root/tg-dr.so && rm /root/tg-dr.so"
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on.log 2>&1
cleanup() {
    dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $1/metadata.json 2>/dev/null)
    case "$dir" in
    /data/local/tmp/native-translation-bench-*) ssh la64-root "$LXC /system/bin/rm -rf $dir" ;;
    esac
}
for b in contract vector scalar; do
    python3 $B --build benchmark-workspace/build-$b --output $L/bench-$b --rounds 3 --perf-stat \
        --cpu-mask 5 --variants native dr0 dr1 > $L/bench-$b.log 2>&1
    echo "$b exit=$?"
    python3 logs/fp-overhead-20261113/summarize_bench.py $L/bench-$b dr0 > $L/bench-$b-summary.txt 2>&1
    cleanup $L/bench-$b
done
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off.log 2>&1
cat $L/bench-contract-summary.txt $L/bench-vector-summary.txt $L/bench-scalar-summary.txt
echo done
