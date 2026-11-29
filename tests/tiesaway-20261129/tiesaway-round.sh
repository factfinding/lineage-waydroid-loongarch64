#!/bin/bash
# berberis.native_ties_away round, with the candidate library from out/
# through LD_LIBRARY_PATH (the deployed library is not touched):
#   1. NativeFpTest (ConvertRoundMatchesExactPath compares FRINTA, FCVTAS and
#      FCVTAU with the exact path, FPSR included) and the keyed-switch tests;
#   2. the device suite by default, with the production test switches, and
#      with them plus pc_relative_addresses and native_ties_away (each in the
#      background on the device and polled);
#   3. libmcmp (tests/libm-20261129) with BERBERIS_HOST_LIBM=0, so the guest
#      libm runs translated (exp, pow, sinf, cosf, expf, powf, round and roundf
#      use FRINTA/FCVTAS), with the switch on: every result must still equal
#      the host libm's;
#   4. perf stat of insnmix libm (guest libm, BERBERIS_HOST_LIBM=0) and
#      fp_convert, switch off and on.
# Dev box, from ~/aosp-la64, while the device is idle. SKIP_SUITES=1 skips
# the full suites, SKIP_LIBMCMP=1 the comparison.
set -u
cd ~/aosp-la64
L=logs/tiesaway-20261129/${ROUND:-r1}
T=lineage-waydroid-loongarch64/tests/tiesaway-20261129
mkdir -p $L
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null < /dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
O=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64
TB=$O/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
LIB=$O/system/lib64/libberberis_arm64.so
echo "test binary $(sha256sum $TB | cut -c1-8) library $(sha256sum $LIB | cut -c1-8)" | tee $L/round.txt
push() {  # local file, container path, mode
    scp -q "$1" la64-root:/root/ta-stage
    ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p \$(dirname $2) && cat > $2 && chmod $3 $2' < /root/ta-stage && rm /root/ta-stage" < /dev/null
}
inside() {  # command inside the container, with a timeout
    timeout ${2:-900} ssh la64-root "$LXC /system/bin/sh -c '$1'" < /dev/null
}
push $TB /data/local/tmp/berberis-la64-tests-cand 0755
push $LIB /data/local/tmp/tg-tiesaway/libberberis_arm64.so 0644
F="NativeFpTest.*:RegisterAllocationQuality.SwitchesDisabledByDefaultAndKeyedSeparately"
inside "cd /data/local/tmp && ./berberis-la64-tests-cand --gtest_filter=$F > ta-targeted.txt 2>&1; grep -E \"^.  (FAILED|PASSED) |NATIVE_TIES_AWAY|NATIVE_FP_CONVERT\" ta-targeted.txt; grep -B2 -A14 Failure ta-targeted.txt | head -80" 3600 | tee $L/targeted.txt
if [ "$(grep "^.  PASSED " $L/targeted.txt | grep -vc " 1 test.$")" != 1 ] ||
    grep -q "^.  FAILED " $L/targeted.txt; then
    echo "targeted tests failed, stopping"
    echo done
    exit 0
fi
PROD=""
for s in HOME_VALUES HOME_RESIDENCY CALL_RETURN_FREQUENCY DATA_RECOVERY TRIVIAL_PARAMETERS COMPACT_BRANCHES \
         NARROW_RESULTS FP_MEMORY_DIRECT LAZY_FLAGS DEAD_PARAMETERS LAZY_FP_UPPER; do
    PROD="$PROD BERBERIS_TEST_$s=1 BERBERIS_$s=1"
done
TIES="BERBERIS_TEST_PC_RELATIVE_ADDRESSES=1 BERBERIS_PC_RELATIVE_ADDRESSES=1 BERBERIS_NATIVE_TIES_AWAY=1"
if [ -z "${SKIP_SUITES:-}" ]; then
    for mode in ${MODES:-default production ties}; do
        case $mode in
        default) env="" ;;
        production) env="$PROD" ;;
        ties) env="$PROD $TIES" ;;
        esac
        # The ssh that starts the run can hang too: the run continues.
        inside "cd /data/local/tmp && rm -f ta-suite-$mode.txt && (env $env ./berberis-la64-tests-cand > ta-suite-$mode.txt 2>&1; echo SUITE_END \$? >> ta-suite-$mode.txt) < /dev/null > /dev/null 2>&1 &" 60
        for i in $(seq 1 120); do
            sleep 30
            inside "grep -q SUITE_END /data/local/tmp/ta-suite-$mode.txt" 60 && break
        done
        {
            echo "suite $mode:"
            inside "grep -E \"^.  (PASSED|FAILED) |SUITE_END\" /data/local/tmp/ta-suite-$mode.txt | grep -v \" 1 test.\$\"" 60
            inside "grep -E \"^.  FAILED  .\" /data/local/tmp/ta-suite-$mode.txt | head -20" 60
        } | tee -a $L/suites.txt
    done
fi
CAND="LD_LIBRARY_PATH=/data/local/tmp/tg-tiesaway"
if [ -z "${SKIP_LIBMCMP:-}" ]; then
    NAME=tiesaway-${ROUND:-r1} GUEST_ENV="$CAND BERBERIS_HOST_LIBM=0 BERBERIS_NATIVE_TIES_AWAY=1" \
        bash lineage-waydroid-loongarch64/tests/libm-20261129/libmcmp-round.sh > $L/libmcmp.log 2>&1
    cp logs/libmcmp-20261129/tiesaway-${ROUND:-r1}.txt $L/libmcmp.txt
    grep -v "^#" $L/libmcmp.txt | sed -E "s/ \(1 ulp.*\) guest hash/ ... hash/" | tee $L/libmcmp-summary.txt
fi
# perf stat: insnmix at scales 1 and 3 (the difference is two scales of the
# kernel alone), with the guest libm, switch off (on=0) and on (on=1).
python3 -c "import runpy; print(' '.join(e for e in runpy.run_path('lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py')['ENV'] if not e.startswith('BERBERIS_PROFILING')))" > $L/bench.env
ENV="$(cat $L/bench.env) $CAND BERBERIS_HOST_LIBM=0"
RUN="/system/bin/taskset 5 /system/bin/env $ENV"
cat > $L/stat.sh <<EOF
LXC="$LXC"
E=cycles,instructions,task-clock
stat() {
    perf stat -x, -e \$E -o /root/tastat.csv -- \$LXC $RUN BERBERIS_NATIVE_TIES_AWAY=\$1 /system/bin/berberis_program_runner_arm64 "\${@:2}" > /root/tastat.out 2>&1
    grep -v '^#' /root/tastat.csv | awk -F, 'NF>2{printf "%s=%s ", \$3, \$1}'
}
for rep in 1 2 3; do
    for c in ${CASES:-libm fp_convert}; do
        for on in 0 1; do
            for s in 1 3; do
                echo "insnmix \$c on=\$on scale=\$s rep=\$rep \$(stat \$on /data/local/tmp/smoke/aarch64/bin/insnmix \$c \$s)"
            done
        done
    done
done
EOF
scp -q $L/stat.sh la64-root:/root/tastat.sh
ssh la64-root "bash /root/tastat.sh" < /dev/null | tee $L/perf-stat.txt
python3 lineage-waydroid-loongarch64/tests/hostlibm-20261129/summarize.py $L/perf-stat.txt | tee $L/perf-summary.txt
echo done
