#!/bin/bash
# Dump and annotate hot generated code of benchmark kernels translated by the
# installed Berberis (or a private library via LIB=/data/local/tmp/<dir>) with
# the production switches. Runs on the dev box; the device is only read.
# Usage: hotdump.sh OUTDIR BUILD name:binary:arg,arg ...
set -eu
out=$1
build=$2
shift 2
W=/home/noctis/aosp-la64
T=$W/lineage-waydroid-loongarch64/tests/translation-gap-20261110
L="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
dir=/data/local/tmp/hotdump-$(basename "$build")
env="BERBERIS_MODE=lite-translate-or-interpret BERBERIS_INTEGER_IR=1 BERBERIS_PROFILING=1"
env="$env BERBERIS_HOT_PROFILE_DIR= BERBERIS_FALLBACK_MONITOR=0 BERBERIS_CODE_CACHE=0"
env="$env BERBERIS_GEAR_SWITCH_THRESHOLD=1000 BERBERIS_JIT_THRESHOLD=4"
env="$env BERBERIS_UNIFIED_NATIVE=1 BERBERIS_NATIVE_FP=1 BERBERIS_LAZY_FPSR=1"
env="$env BERBERIS_HOST_MASK_CACHE=1 ${EXTRA_ENV:-}"
if [ -n "${LIB:-}" ]; then
    env="$env LD_LIBRARY_PATH=$LIB"
fi

mkdir -p "$out"
tar -C "$build/aarch64/bin" -cf - . |
    ssh la64-root "$L /system/bin/sh -c 'rm -rf $dir && mkdir -p $dir && tar -xf - -C $dir'"
scp -q "${DUMP_TOOL:-$T/dump-hot-code.py}" la64-root:/root/dump-hot-code.py
ssh la64-root "$L /system/bin/sha256sum /system/lib64/libberberis_arm64.so ${LIB:+$LIB/libberberis_arm64.so}" \
    > "$out/libraries.txt"
echo "$env" > "$out/env.txt"

for spec in "$@"; do
    IFS=: read -r name binary args <<< "$spec"
    args=${args//,/ }
    echo "== $name"
    ssh la64-root "
set -eu
rm -rf /root/hotdump/$name
mkdir -p /root/hotdump/$name
timeout 300 $L /system/bin/taskset 1 /system/bin/env $env \
    /system/bin/berberis_program_runner_arm64 $dir/$binary $args > /root/hotdump/$name/stdout 2>&1 &
python3 /root/dump-hot-code.py '$dir/$binary $args' /root/hotdump/$name/dump 3
wait
touch /root/hotdump/$name/dump/costs.map
"
    mkdir -p "$out/$name"
    scp -q -r "la64-root:/root/hotdump/$name/." "$out/$name/"
    python3 "$T/annotate-hot-code.py" "$out/$name/dump" 4 > "$out/$name/annotated.txt"
    head -1 "$out/$name/annotated.txt"
done
