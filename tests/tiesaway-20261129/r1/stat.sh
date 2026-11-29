LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
E=cycles,instructions,task-clock
stat() {
    perf stat -x, -e $E -o /root/tastat.csv -- $LXC /system/bin/taskset 5 /system/bin/env BERBERIS_MODE=lite-translate-or-interpret BERBERIS_INTEGER_IR=1 BERBERIS_HOT_PROFILE_DIR= BERBERIS_FALLBACK_MONITOR=0 BERBERIS_CODE_CACHE=0 BERBERIS_GEAR_SWITCH_THRESHOLD=1000 BERBERIS_JIT_THRESHOLD=4 LD_LIBRARY_PATH=/data/local/tmp/tg-tiesaway BERBERIS_HOST_LIBM=0 BERBERIS_NATIVE_TIES_AWAY=$1 /system/bin/berberis_program_runner_arm64 "${@:2}" > /root/tastat.out 2>&1
    grep -v '^#' /root/tastat.csv | awk -F, 'NF>2{printf "%s=%s ", $3, $1}'
}
for rep in 1 2 3; do
    for c in libm fp_convert; do
        for on in 0 1; do
            for s in 1 3; do
                echo "insnmix $c on=$on scale=$s rep=$rep $(stat $on /data/local/tmp/smoke/aarch64/bin/insnmix $c $s)"
            done
        done
    done
done
