#!/bin/bash
# berberis.host_libm round, with the candidate library from out/ through
# LD_LIBRARY_PATH (the deployed library is not touched):
#   1. device tests: HostLibm*, LeafHostCall*, HostBridgeBoundary*, then the
#      full suite with the device properties and with BERBERIS_HOST_LIBM=1
#      (each run in the background on the device and polled: the ssh of a
#      full suite has hung after the run before);
#   2. libmcmp (tests/libm-20261129) with the switch on: every guest result
#      now comes from the host function through the new trampolines, and must
#      still equal the host's; expf/powf also through their proxied stubs
#      (LIBMCMP_PLAIN), with the switch off and on;
#   3. perf stat of insnmix libm, libc_memcpy, call, int_alu and of bullet
#      (fall, ragdolls) and scimark fft, switch off and on.
# Dev box, from ~/aosp-la64, while the device is idle. SKIP_SUITES=1 skips
# the full suites.
set -u
cd ~/aosp-la64
L=logs/hostlibm-20261129/${ROUND:-r1}
T=lineage-waydroid-loongarch64/tests/hostlibm-20261129
mkdir -p $L
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
O=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64
TB=$O/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
LIB=$O/system/lib64/libberberis_arm64.so
echo "test binary $(sha256sum $TB | cut -c1-8) library $(sha256sum $LIB | cut -c1-8)" | tee $L/round.txt
push() {  # local file, container path, mode
    scp -q "$1" la64-root:/root/hl-stage
    ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p \$(dirname $2) && cat > $2 && chmod $3 $2' < /root/hl-stage && rm /root/hl-stage" < /dev/null
}
inside() {  # command inside the container
    ssh la64-root "$LXC /system/bin/sh -c '$1'" < /dev/null
}
push $TB /data/local/tmp/berberis-la64-tests-hostlibm 0755
push $LIB /data/local/tmp/tg-hostlibm/libberberis_arm64.so 0644
inside "cd /data/local/tmp && ./berberis-la64-tests-hostlibm --gtest_filter=HostLibm*:LeafHostCall*:HostBridgeBoundary* > hl-targeted.txt 2>&1; grep -E \"^.  (OK|FAILED|PASSED) \" hl-targeted.txt; grep -B2 -A12 Failure hl-targeted.txt | head -60" | tee $L/targeted.txt
if [ -z "${SKIP_SUITES:-}" ]; then
    for mode in default hostlibm; do
        case $mode in
        default) env="" ;;
        hostlibm) env="BERBERIS_HOST_LIBM=1" ;;
        esac
        inside "cd /data/local/tmp && rm -f hl-suite-$mode.txt && (env $env ./berberis-la64-tests-hostlibm > hl-suite-$mode.txt 2>&1; echo SUITE_END \$? >> hl-suite-$mode.txt) < /dev/null > /dev/null 2>&1 &"
        for i in $(seq 1 120); do
            sleep 30
            inside "grep -q SUITE_END /data/local/tmp/hl-suite-$mode.txt" && break
        done
        {
            echo "suite $mode:"
            inside "grep -E \"^.  (PASSED|FAILED) |SUITE_END\" /data/local/tmp/hl-suite-$mode.txt | grep -v \" 1 test.\$\""
            inside "grep -E \"^.  FAILED  .\" /data/local/tmp/hl-suite-$mode.txt | head -20"
        } | tee -a $L/suites.txt
    done
fi
# libmcmp: every function with the switch on, then the stubs off and on.
python3 -c "import runpy; print(' '.join(e for e in runpy.run_path('lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py')['ENV'] if not e.startswith('BERBERIS_PROFILING')))" > $L/bench.env
CAND="LD_LIBRARY_PATH=/data/local/tmp/tg-hostlibm"
NAME=hostlibm-${ROUND:-r1} GUEST_ENV="$CAND BERBERIS_HOST_LIBM=1" bash lineage-waydroid-loongarch64/tests/libm-20261129/libmcmp-round.sh > $L/libmcmp-on.log 2>&1
cp logs/libmcmp-20261129/hostlibm-${ROUND:-r1}.txt $L/libmcmp-on.txt
for on in 0 1; do
    NAME=stubs-$on-${ROUND:-r1} FUNCS="expf powf" GUEST_ENV="$CAND BERBERIS_HOST_LIBM=$on LIBMCMP_PLAIN=1" \
        bash lineage-waydroid-loongarch64/tests/libm-20261129/libmcmp-round.sh > $L/libmcmp-stubs-$on.log 2>&1
    cp logs/libmcmp-20261129/stubs-$on-${ROUND:-r1}.txt $L/libmcmp-stubs-$on.txt
done
grep -hv "^#" $L/libmcmp-on.txt $L/libmcmp-stubs-0.txt $L/libmcmp-stubs-1.txt | sed -E "s/ \(1 ulp.*\) guest hash/ ... hash/" | tee $L/libmcmp-summary.txt
# perf stat: insnmix at scales 1 and 3 (the difference is two scales of the
# kernel alone), bullet and scimark fft once per repetition.
ENV="$(cat $L/bench.env) $CAND"
RUN="/system/bin/taskset 5 /system/bin/env $ENV"
cat > $L/stat.sh <<EOF
LXC="$LXC"
E=cycles,instructions,task-clock
stat() {
    perf stat -x, -e \$E -o /root/hlstat.csv -- \$LXC $RUN BERBERIS_HOST_LIBM=\$1 /system/bin/berberis_program_runner_arm64 "\${@:2}" > /root/hlstat.out 2>&1
    grep -v '^#' /root/hlstat.csv | awk -F, 'NF>2{printf "%s=%s ", \$3, \$1}'
}
for rep in 1 2 3; do
    for c in ${CASES:-libm libc_memcpy call int_alu}; do
        for on in 0 1; do
            for s in 1 3; do
                echo "insnmix \$c on=\$on scale=\$s rep=\$rep \$(stat \$on /data/local/tmp/smoke/aarch64/bin/insnmix \$c \$s)"
            done
        done
    done
    for k in "bullet 1 20" "bullet 3 20" "scimark fft 4096"; do
        for on in 0 1; do
            echo "kernel \${k// /_} on=\$on rep=\$rep \$(stat \$on /data/local/tmp/smoke/aarch64/bin/\$k)"
        done
    done
done
EOF
scp -q $L/stat.sh la64-root:/root/hlstat.sh
ssh la64-root "bash /root/hlstat.sh" < /dev/null | tee $L/perf-stat.txt
python3 $T/summarize.py $L/perf-stat.txt | tee $L/perf-summary.txt
echo done
