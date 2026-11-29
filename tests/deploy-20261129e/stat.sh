run() {
    perf stat -x, -e cycles,instructions -o /root/pestat.csv -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/taskset 5 /system/bin/env $2 /system/bin/berberis_program_runner_arm64 /data/local/tmp/smoke/aarch64/bin/insnmix $1 $3 > /root/pestat.out 2>&1
    echo "$1 env=[$2] scale=$3 $(grep -v '^#' /root/pestat.csv | awk -F, 'NF>2{printf "%s=%s ", $3, $1}')"
}
for s in 1 3; do
    for c in fp_add_mul fp_convert; do
        run $c "" $s
        run $c "BERBERIS_UNREAD_DESTINATION=0 BERBERIS_KNOWN_ZERO_UPPER=0" $s
    done
    run bitfield "" $s
    run bitfield "BERBERIS_REGION_OPTIMIZATION=0" $s
done
