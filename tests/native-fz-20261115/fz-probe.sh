#!/bin/bash
# FZ probe: deployed library vs candidate with berberis.native_fz off/on,
# all production switches pinned, AOT paused. Runs on the dev box.
cd ~/aosp-la64
L=logs/native-fz-20261115
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
BASE="BERBERIS_MODE=lite-translate-or-interpret BERBERIS_INTEGER_IR=1 BERBERIS_PROFILING=0"
BASE="$BASE BERBERIS_FALLBACK_MONITOR=0 BERBERIS_CODE_CACHE=0"
BASE="$BASE BERBERIS_GEAR_SWITCH_THRESHOLD=1000 BERBERIS_JIT_THRESHOLD=4"
BASE="$BASE BERBERIS_UNIFIED_NATIVE=1 BERBERIS_NATIVE_FP=1 BERBERIS_LAZY_FPSR=1"
BASE="$BASE BERBERIS_HOST_MASK_CACHE=1 BERBERIS_FP_RESULT_INSERT=1 BERBERIS_FPCR_FLAG=1"
BASE="$BASE BERBERIS_LBT_ACROSS_FP=1 BERBERIS_FP_SPECIAL_FALLBACK=1"
BASE="$BASE BERBERIS_SPILL_SLOT_COALESCING=1 BERBERIS_CALLEE_SAVED_GPRS=1"
BASE="$BASE BERBERIS_LOOP_FREQUENCY_ALLOCATION=1 BERBERIS_GEORGE_COALESCING=1"
BASE="$BASE BERBERIS_SINK_PURE_NODES=1 BERBERIS_EAGER_FP_ENVIRONMENT=1"
BASE="$BASE BERBERIS_REGION_TAILS=1 BERBERIS_BITWISE_FP_SKIP_FCSR=1"
BASE="$BASE BERBERIS_CHAINED_FP_MODE=1 BERBERIS_DEFERRED_FPSR_FLAGS=1"
scp -q $L/fz/libberberis_arm64.so la64-root:/root/tg-fz.so
$SSH la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/tg-fz && cat > /data/local/tmp/tg-fz/libberberis_arm64.so && chmod 0644 /data/local/tmp/tg-fz/libberberis_arm64.so' < /root/tg-fz.so && rm /root/tg-fz.so; $LXC /system/bin/sha256sum /data/local/tmp/tg-fz/libberberis_arm64.so"
pids=$($SSH la64-root "pgrep -f '^/system/bin/berberis_aot' | tr '\n' ' '")
echo "pausing AOT: $pids"
trap '$SSH la64-root "kill -CONT $pids 2>/dev/null"' EXIT
$SSH la64-root "kill -STOP $pids"
for round in 1 2 3; do
    for v in deployed fzoff fzon; do
        case $v in
        deployed) env="$BASE" ;;
        fzoff) env="$BASE BERBERIS_NATIVE_FZ=0 LD_LIBRARY_PATH=/data/local/tmp/tg-fz" ;;
        fzon) env="$BASE BERBERIS_NATIVE_FZ=1 LD_LIBRARY_PATH=/data/local/tmp/tg-fz" ;;
        esac
        echo "== $v round $round"
        $SSH la64-root "$LXC /system/bin/taskset 1 /system/bin/env $env /system/bin/berberis_program_runner_arm64 /data/local/tmp/fz_probe"
    done
done
