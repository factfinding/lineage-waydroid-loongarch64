#!/bin/bash
# Build fault_probe and run it under berberis_program_runner_arm64 with the
# production switches and the candidate library, with berberis.data_recovery
# off and on. Runs on the dev box.
set -eu
cd ~/aosp-la64
T=lineage-waydroid-loongarch64/tests/data-recovery-20261121
L=logs/data-recovery-20261121
mkdir -p $L
NDK=android-sdk/ndk/28.0.13004108/toolchains/llvm/prebuilt/linux-x86_64/bin
$NDK/aarch64-linux-android29-clang -O2 -o $L/fault_probe $T/fault_probe.c
LIB=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/system/lib64/libberberis_arm64.so
echo "library $(sha256sum $LIB | cut -c1-8)"
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
SSH="ssh -o ServerAliveInterval=15 -o ServerAliveCountMax=4"
scp -q $L/fault_probe la64-root:/root/fault_probe
scp -q $LIB la64-root:/root/libberberis_arm64-datarec.so
$SSH la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/datarec-lib && cat > /data/local/tmp/fault_probe && chmod 0755 /data/local/tmp/fault_probe' < /root/fault_probe && $LXC /system/bin/sh -c 'cat > /data/local/tmp/datarec-lib/libberberis_arm64.so' < /root/libberberis_arm64-datarec.so && rm /root/fault_probe /root/libberberis_arm64-datarec.so"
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
BASE="$BASE LD_LIBRARY_PATH=/data/local/tmp/datarec-lib"
for on in 0 1; do
    echo "== BERBERIS_DATA_RECOVERY=$on"
    $SSH la64-root "$LXC /system/bin/env $BASE BERBERIS_DATA_RECOVERY=$on /system/bin/berberis_program_runner_arm64 /data/local/tmp/fault_probe; echo exit \$?"
done
