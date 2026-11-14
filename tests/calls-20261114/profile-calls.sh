#!/bin/bash
# Where do the worst kernels still spend their time with the deployed library
# (d5f0529f) and all fourteen production switches pinned? Whole-process perf
# by module and symbol, plus a dump of the hot generated regions. Runs on the
# dev box from ~/aosp-la64; the device is quieted and restored afterwards.
set -u
cd ~/aosp-la64
L=logs/calls-20261114
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
mkdir -p $L
# The production value; never record a value left behind by an aborted run.
TIMEOUT=60000
echo "screen_off_timeout before=$(ssh la64-root "$LXC /system/bin/settings get system screen_off_timeout"), restoring to $TIMEOUT"
ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout 1800000; timeout 20 $LXC /system/bin/input keyevent KEYCODE_WAKEUP"
logs/fp-overhead-20261113/quiet.sh on > $L/quiet-on.log 2>&1
SW="BERBERIS_FP_RESULT_INSERT=1 BERBERIS_FPCR_FLAG=1 BERBERIS_LBT_ACROSS_FP=1"
SW="$SW BERBERIS_FP_SPECIAL_FALLBACK=1 BERBERIS_SPILL_SLOT_COALESCING=1 BERBERIS_CALLEE_SAVED_GPRS=1"
SW="$SW BERBERIS_LOOP_FREQUENCY_ALLOCATION=1 BERBERIS_GEORGE_COALESCING=1 BERBERIS_SINK_PURE_NODES=1"
SW="$SW BERBERIS_EAGER_FP_ENVIRONMENT=1"
# Old dumps in /root/hotdump must not stand in for a failed sample.
ssh la64-root "rm -rf /root/hotdump"
for spec in montecarlo:scimark:montecarlo,640 fft:scimark:fft,4096 \
    Reductions-flt:Reductions-flt:256,17 bullet-ragdolls:bullet:3,20; do
    EXTRA_ENV="$SW" DUMP_TOOL=logs/fp-overhead-20261113/dump-hot-code.py \
        logs/fp-overhead-20261113/hotdump.sh $L/hot benchmark-workspace/build-contract "$spec" \
        >> $L/hotdump.log 2>&1
    echo "hotdump $spec exit=$?"
done
for k in montecarlo fft Reductions-flt bullet-ragdolls; do
    ssh la64-root "test -s /root/hotdump/$k/dump/perf.data && perf report -i /root/hotdump/$k/dump/perf.data --stdio --sort dso 2>/dev/null | grep -v '^#' | grep -v '^\$' | head -12" > $L/$k-dso.txt
    ssh la64-root "test -s /root/hotdump/$k/dump/perf.data && perf report -i /root/hotdump/$k/dump/perf.data --stdio --sort dso,sym 2>/dev/null | grep -v '^#' | grep -v '^\$' | head -60" > $L/$k-sym.txt
done
logs/fp-overhead-20261113/quiet.sh off > $L/quiet-off.log 2>&1
ssh la64-root "$LXC /system/bin/settings put system screen_off_timeout $TIMEOUT"
echo "screen_off_timeout restored=$(ssh la64-root "$LXC /system/bin/settings get system screen_off_timeout")"
echo done
