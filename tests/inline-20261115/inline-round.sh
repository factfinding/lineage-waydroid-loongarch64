#!/bin/bash
# berberis.call_inlining round: device tests, then the full tier for the
# contract, vector and scalar builds with the AOT broker and workers paused.
cd ~/aosp-la64
L=logs/inline-20261115
D=logs/fpsr-defer-20261115
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
PROD=$(grep -A5 '^PROD=' $D/suites.sh | tr -d '\\n' | sed 's/^PROD="//; s/".*//')
RUNTIME="CallInlining*:FpsrFlagsTest*:Arm64ExecuteGuest*:HotProfile*:PersistentCodeCache*"
$SSH la64-root "waydroid container unfreeze; timeout 20 $LXC /system/bin/settings put system screen_off_timeout 1800000; timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP" > /dev/null 2>&1
export BIN=$L/inline/berberis_runtime_arm64_loongarch64_tests
bash logs/aot-idle-20261115/run-device-test.sh $L/test-default.log
TEST_ENV="$PROD BERBERIS_DEFERRED_FPSR_FLAGS=1 BERBERIS_CALL_INLINING=1" \
    bash logs/aot-idle-20261115/run-device-test.sh $L/test-inline.log --gtest_filter="$RUNTIME"
grep -H "^\[  FAILED  \] [A-Z]" $L/test-*.log | grep -v "(" | sort -u
grep -h "FPSR_FLAGS" $L/test-*.log
if grep -q "^\[  FAILED  \] [A-Z]" $L/test-inline.log; then echo "tests failed, no bench"; exit 1; fi
for attempt in 1 2 3; do
    scp -q -o ServerAliveInterval=15 $L/inline/libberberis_arm64.so la64-root:/root/tg-inline.so
    $SSH la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/tg-inline && cat > /data/local/tmp/tg-inline/libberberis_arm64.so && chmod 0644 /data/local/tmp/tg-inline/libberberis_arm64.so' < /root/tg-inline.so && rm /root/tg-inline.so"
    have=$($SSH la64-root "$LXC /system/bin/sha256sum /data/local/tmp/tg-inline/libberberis_arm64.so" | cut -c1-64)
    [ "$have" = "$(sha256sum $L/inline/libberberis_arm64.so | cut -c1-64)" ] && break
    [ $attempt = 3 ] && { echo "staging failed"; exit 2; }
done
echo "staged ${have:0:16}"
pids=$($SSH la64-root "pgrep -f '^/system/bin/berberis_aot' | tr '\n' ' '")
echo "pausing AOT: $pids"
resume() { $SSH la64-root "kill -CONT $pids 2>/dev/null"; $SSH la64-root "$LXC /system/bin/settings put system screen_off_timeout 60000"; }
trap resume EXIT
$SSH la64-root "kill -STOP $pids"
act0=$($SSH la64-root "$LXC /system/bin/dumpsys power" | grep -m1 mLastUserActivityTime)
for b in contract vector scalar; do
    python3 lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py \
        --build benchmark-workspace/build-$b --output $L/inline-$b --rounds 3 --perf-stat \
        --variants native il0 ilbase ilon > $L/inline-$b.log 2>&1
    echo "$b exit=$?"
    python3 logs/fp-overhead-20261113/summarize_bench.py $L/inline-$b il0 > $L/inline-$b-summary.txt 2>&1; python3 logs/fp-overhead-20261113/summarize_bench.py $L/inline-$b ilbase > $L/inline-$b-summary-ilbase.txt 2>&1
    dir=$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['remote_directory'])" $L/inline-$b/metadata.json)
    case "$dir" in
    /data/local/tmp/native-translation-bench-*) $SSH la64-root "$LXC /system/bin/rm -rf $dir" ;;
    esac
done
act1=$($SSH la64-root "$LXC /system/bin/dumpsys power" | grep -m1 mLastUserActivityTime)
echo "user activity before: $act0"
echo "user activity after:  $act1"
echo done
