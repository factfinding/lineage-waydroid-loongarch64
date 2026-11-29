LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
E=cycles,instructions,task-clock
stat() {
    perf stat -x, -e $E -o /root/hlstat.csv -- $LXC /system/bin/taskset 5 /system/bin/env BERBERIS_MODE=lite-translate-or-interpret BERBERIS_INTEGER_IR=1 BERBERIS_HOT_PROFILE_DIR= BERBERIS_FALLBACK_MONITOR=0 BERBERIS_CODE_CACHE=0 BERBERIS_GEAR_SWITCH_THRESHOLD=1000 BERBERIS_JIT_THRESHOLD=4 LD_LIBRARY_PATH=/data/local/tmp/tg-hostlibm BERBERIS_HOST_LIBM=$1 /system/bin/berberis_program_runner_arm64 "${@:2}" > /root/hlstat.out 2>&1
    grep -v '^#' /root/hlstat.csv | awk -F, 'NF>2{printf "%s=%s ", $3, $1}'
}
for rep in 1 2 3; do
    for c in libm libc_memcpy call int_alu; do
        for on in 0 1; do
            for s in 1 3; do
                echo "insnmix $c on=$on scale=$s rep=$rep $(stat $on /data/local/tmp/smoke/aarch64/bin/insnmix $c $s)"
            done
        done
    done
    for k in "bullet 1 20" "bullet 3 20" "scimark fft 4096"; do
        for on in 0 1; do
            echo "kernel ${k// /_} on=$on rep=$rep $(stat $on /data/local/tmp/smoke/aarch64/bin/$k)"
        done
    done
done
