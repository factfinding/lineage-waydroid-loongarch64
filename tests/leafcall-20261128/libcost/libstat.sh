#!/bin/bash
# perf stat of insnmix libc_memcpy / libm, native and translated (deployed library and
# properties, the benchmark environment of run-native-translation-bench.py), at scale
# 1 and 3; the difference is two scales of the kernel alone. Device host, as root.
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
E=cycles,instructions,branches,branch-misses,L1-dcache-load-misses
ENV=$(grep -v '^BERBERIS_PROFILING=1$' /root/deployed.env | tr '\n' ' ')
for c in libc_memcpy libm; do
    for arch in loongarch64 aarch64; do
        if [ $arch = loongarch64 ]; then
            run="/data/local/tmp/smoke/loongarch64/bin/insnmix"
        else
            run="/system/bin/env $ENV /system/bin/berberis_program_runner_arm64 /data/local/tmp/smoke/aarch64/bin/insnmix"
        fi
        for s in 1 3; do
            perf stat -x, -e $E -o /root/libstat.csv -- $LXC /system/bin/taskset 5 $run $c $s > /root/libstat.out 2>&1
            echo "$c $arch $s $(grep -c BENCH_END /root/libstat.out) $(grep -v '^#' /root/libstat.csv | awk -F, 'NF>2{printf "%s=%s ", $3, $1}')"
        done
    done
done
