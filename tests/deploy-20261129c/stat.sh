for c in fp_compare fp_convert; do
    for env in "" "BERBERIS_LAZY_FP_UPPER=0"; do
        for s in 1 3; do
            perf stat -x, -e cycles,instructions -o /root/lustat.csv -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/taskset 5 /system/bin/env $env /system/bin/berberis_program_runner_arm64 /data/local/tmp/smoke/aarch64/bin/insnmix $c $s > /root/lustat.out 2>&1
            echo "$c env=[$env] scale=$s $(grep -v '^#' /root/lustat.csv | awk -F, 'NF>2{printf "%s=%s ", $3, $1}')"
        done
    done
done
