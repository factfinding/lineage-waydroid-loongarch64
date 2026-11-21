#!/bin/sh
# On the device host as root: a flat CPU profile of compiling the largest
# function-level unit of libijkffext.so (128 KiB of hand-written NEON without
# CFI), with the unstripped test binary under /root/symfs-overlay.
set -e
L=$(ls /home/noctis/.local/share/waydroid/data/app/*/tv.danmaku.bili-*/lib/arm64/libijkffext.so)
L=/data/app/${L#/home/noctis/.local/share/waydroid/data/app/}
perf record -F 1999 -o /root/ijk.perf -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- \
    /system/bin/env BERBERIS_COMPILE_BENCH=$L@/data/local/tmp/ijk-top1.txt BERBERIS_COMPILE_BENCH_UNITS=1 \
    BERBERIS_COMPILE_BENCH_VARIANTS=1 /data/local/tmp/berberis-la64-tests-overlay \
    --gtest_filter='CompileTimeBenchmark.*' > /dev/null 2>&1
perf report -i /root/ijk.perf --symfs=/root/symfs-overlay --sort symbol --stdio 2>/dev/null |
    grep -v '^#' | grep -v '^$' | head -30 | cut -c1-160
