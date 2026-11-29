run() {
    perf stat -x, -e cycles,instructions -o /root/pdstat.csv -- lxc-attach -P /var/lib/waydroid/lxc -n waydroid -- /system/bin/taskset 5 /system/bin/env $2 /system/bin/berberis_program_runner_arm64 /data/local/tmp/smoke/aarch64/bin/insnmix $1 $3 > /root/pdstat.out 2>&1
    echo "$1 env=[$2] scale=$3 $(grep -v '^#' /root/pdstat.csv | awk -F, 'NF>2{printf "%s=%s ", $3, $1}')"
}
for s in 1 3; do
    run libc_memcpy "" $s
    run libc_memcpy "BERBERIS_PC_RELATIVE_ADDRESSES=0" $s
    run libm "BERBERIS_HOST_LIBM=0" $s
    run libm "BERBERIS_HOST_LIBM=0 BERBERIS_NATIVE_TIES_AWAY=0" $s
done
