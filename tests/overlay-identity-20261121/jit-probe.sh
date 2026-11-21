#!/bin/sh
# On the device host as root: one libc_workout run with a fresh persistent JIT
# cache directory and the candidate library; what the cache wrote.
# usage: jit-probe.sh ROUNDS [extra env, e.g. BERBERIS_OVERLAY_IDENTITY=0]
set -e
H=/home/noctis/.local/share/waydroid/data/local/tmp/jit-probe
D=/data/local/tmp/jit-probe
rm -rf $H
mkdir -p $H/lib
cp /home/noctis/libberberis_arm64-overlay.so $H/lib/libberberis_arm64.so
chmod 755 $H $H/lib
rounds=$1
shift
for run in 1 2; do
    start=$(date +%s.%N)
    lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/env \
        LD_LIBRARY_PATH=$D/lib BERBERIS_AOT_SYSTEM_SOCKET=$D/none BERBERIS_CODE_CACHE=1 \
        BERBERIS_CODE_CACHE_DIR=$D/cache BERBERIS_PROFILING=1 "$@" \
        /system/bin/sh -c 'echo pid=$$; exec /system/bin/berberis_program_runner_arm64 /data/local/tmp/libc_workout '$rounds > $H/run$run.txt 2>&1
    end=$(date +%s.%N)
    pid=$(sed -n 's/^pid=//p' $H/run$run.txt)
    echo "run $run: $(echo "$end - $start" | bc) s, output $(tail -1 $H/run$run.txt)"
    sleep 1
    records=0
    bytes=0
    for f in $H/cache/v3-*.bin; do
        [ -f "$f" ] || continue
        records=$((records + $(od -An -t u8 -j 8 -N 8 "$f")))
        bytes=$((bytes + $(stat -c %s "$f")))
    done
    echo "  cache: $records records, $bytes bytes"
    lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/logcat -d --pid $pid 2>/dev/null |
        grep -o 'compile-hist tier=[12] cache_hits=[0-9]* aot_hits=[0-9]*' | sort | uniq | tail -4
done
rm -rf $H
