for env in "" "BERBERIS_HOST_LIBM=0"; do
    for s in 1 3; do
        perf stat -x, -e cycles,instructions -o /root/hlstat.csv -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/taskset 5 /system/bin/env $env /system/bin/berberis_program_runner_arm64 /data/local/tmp/smoke/aarch64/bin/insnmix libm $s > /root/hlstat.out 2>&1
        echo "libm env=[$env] scale=$s $(grep -v '^#' /root/hlstat.csv | awk -F, 'NF>2{printf "%s=%s ", $3, $1}')"
    done
done
