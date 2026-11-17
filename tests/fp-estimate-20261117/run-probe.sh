#!/bin/bash
# Build estimate_probe and run it under berberis_program_runner_arm64 with
# the production switches (pinned to CPU 0). Runs on the dev box.
# Usage: run-probe.sh [LIBRARY_DIR_IN_CONTAINER]   (default: deployed library)
# EXTRA adds environment settings, for example
#   EXTRA="BERBERIS_NATIVE_FP_STEP=1 BERBERIS_FAST_ESTIMATE=0"
set -eu
cd ~/aosp-la64
T=lineage-waydroid-loongarch64/tests/fp-estimate-20261117
L=logs/fp-estimate-20261117
mkdir -p $L
NDK=android-sdk/ndk/28.0.13004108/toolchains/llvm/prebuilt/linux-x86_64/bin
$NDK/aarch64-linux-android29-clang -O2 -o $L/estimate_probe $T/estimate_probe.c -lm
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
BASE="$BASE BERBERIS_CHAINED_FP_MODE=1 BERBERIS_DEFERRED_FPSR_FLAGS=1 BERBERIS_NATIVE_FZ=1"
[ $# -ge 1 ] && BASE="$BASE LD_LIBRARY_PATH=$1"
BASE="$BASE ${EXTRA:-}"
scp -q $L/estimate_probe la64-root:/root/estimate_probe
$SSH la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/estimate_probe && chmod 0755 /data/local/tmp/estimate_probe' < /root/estimate_probe && rm /root/estimate_probe"
$SSH la64-root "$LXC /system/bin/taskset 1 /system/bin/env $BASE /system/bin/berberis_program_runner_arm64 /data/local/tmp/estimate_probe"
