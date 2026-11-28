LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
E=cycles,instructions,branches,branch-misses
for c in libc_memcpy libm call int_alu; do
    for leaf in 0 1; do
        for s in 1 3; do
            perf stat -x, -e $E -o /root/leafstat.csv -- $LXC /system/bin/taskset 5 /system/bin/env BERBERIS_MODE=lite-translate-or-interpret BERBERIS_INTEGER_IR=1 BERBERIS_HOT_PROFILE_DIR= BERBERIS_FALLBACK_MONITOR=0 BERBERIS_CODE_CACHE=0 BERBERIS_GEAR_SWITCH_THRESHOLD=1000 BERBERIS_JIT_THRESHOLD=4 LD_LIBRARY_PATH=/data/local/tmp/tg-leaf BERBERIS_LEAF_HOST_CALLS=$leaf /system/bin/berberis_program_runner_arm64 /data/local/tmp/smoke/aarch64/bin/insnmix $c $s > /root/leafstat.out 2>&1
            echo "$c leaf=$leaf scale=$s runs=$(grep -c BENCH_END /root/leafstat.out) $(grep -v '^#' /root/leafstat.csv | awk -F, 'NF>2{printf "%s=%s ", $3, $1}')"
        done
    done
done
