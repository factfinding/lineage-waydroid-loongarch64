#!/bin/bash
# berberis.leaf_host_calls round: device tests (the leaf and host bridge
# tests, then the full suite by default and with the switch), the guest probe
# leafprobe-aarch64 with the switch off and on (outputs must match), and
# perf stat of insnmix libc_memcpy, strcmp-free cases unchanged. Uses the
# candidate library from out/ through LD_LIBRARY_PATH; the deployed library is
# not touched. Dev box, from ~/aosp-la64, while the device is idle.
# SKIP_SUITES=1 skips the device suites.
set -u
cd ~/aosp-la64
L=logs/leafcall-20261128/${ROUND:-r1}
mkdir -p $L
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
O=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64
T=$O/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
LIB=$O/system/lib64/libberberis_arm64.so
echo "test binary $(sha256sum $T | cut -c1-8) library $(sha256sum $LIB | cut -c1-8)"
push() {  # local file, container path, mode
    scp -q "$1" la64-root:/root/leaf-stage
    ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p \$(dirname $2) && cat > $2 && chmod $3 $2' < /root/leaf-stage && rm /root/leaf-stage"
}
if [ -z "${SKIP_SUITES:-}" ]; then
    push $T /data/local/tmp/berberis-la64-tests-leaf 0755
    ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp && ./berberis-la64-tests-leaf --gtest_filter=LeafHostCall*:HostBridgeBoundary* > /data/local/tmp/leaf-targeted.txt 2>&1'"
    ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  (OK|FAILED|PASSED) \" /data/local/tmp/leaf-targeted.txt; grep -B2 -A12 \"Failure\" /data/local/tmp/leaf-targeted.txt | head -60'" | tee $L/targeted.txt
    for mode in default leaf; do
        case $mode in
        default) env="" ;;
        leaf) env="BERBERIS_LEAF_HOST_CALLS=1" ;;
        esac
        ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp && $env ./berberis-la64-tests-leaf > /data/local/tmp/leaf-suite-$mode.txt 2>&1'"
        summary=$(ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  (PASSED|FAILED) \" /data/local/tmp/leaf-suite-$mode.txt | tail -2'")
        echo "suite $mode: $summary" | tee -a $L/suites.txt
        ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  FAILED  .\" /data/local/tmp/leaf-suite-$mode.txt | head -20'" | tee -a $L/suites.txt
    done
fi
push $LIB /data/local/tmp/tg-leaf/libberberis_arm64.so 0644
python3 -c "import runpy; print(' '.join(e for e in runpy.run_path('lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py')['ENV'] if not e.startswith('BERBERIS_PROFILING')))" > $L/bench.env
SECTIONS="c n sl" ROUND=${ROUND:-r1} bash logs/leafcall-20261128/probe.sh | tee $L/probe.txt
ENV="$(cat $L/bench.env) LD_LIBRARY_PATH=/data/local/tmp/tg-leaf"
RUN="/system/bin/taskset 5 /system/bin/env $ENV"
# perf stat of insnmix cases on the host, scale 1 and 3 (the difference is
# two scales of the kernel alone).
cat > $L/stat.sh <<EOF
LXC="$LXC"
E=cycles,instructions,branches,branch-misses
for c in ${CASES:-libc_memcpy libm call int_alu}; do
    for leaf in 0 1; do
        for s in 1 3; do
            perf stat -x, -e \$E -o /root/leafstat.csv -- \$LXC $RUN BERBERIS_LEAF_HOST_CALLS=\$leaf /system/bin/berberis_program_runner_arm64 /data/local/tmp/smoke/aarch64/bin/insnmix \$c \$s > /root/leafstat.out 2>&1
            echo "\$c leaf=\$leaf scale=\$s runs=\$(grep -c BENCH_END /root/leafstat.out) \$(grep -v '^#' /root/leafstat.csv | awk -F, 'NF>2{printf "%s=%s ", \$3, \$1}')"
        done
    done
done
EOF
scp -q $L/stat.sh la64-root:/root/leafstat.sh
ssh la64-root "bash /root/leafstat.sh" | tee $L/perf-stat.txt
python3 - $L/perf-stat.txt <<'EOF'
import collections, re, sys
rows = collections.defaultdict(dict)
for line in open(sys.argv[1]):
    m = re.match(r"(\S+) leaf=(\d) scale=(\d) runs=\d+ (.*)", line)
    if not m:
        continue
    values = dict(kv.split("=") for kv in m.group(4).split())
    rows[(m.group(1), m.group(2))][m.group(3)] = {k: float(v) for k, v in values.items()}
iterations = {"libc_memcpy": 10e6, "libm": 5e6}
for (case, leaf), scales in sorted(rows.items()):
    if "1" not in scales or "3" not in scales:
        continue
    d = {k: scales["3"][k] - scales["1"][k] for k in scales["1"]}
    if case in iterations:
        n = 2 * 3 * iterations[case]
        print("%-12s leaf=%s  cycles/iter %8.1f  insns/iter %8.1f  IPC %.2f" % (
            case, leaf, d["cycles"] / n, d["instructions"] / n, d["instructions"] / d["cycles"]))
    else:
        print("%-12s leaf=%s  kernel cycles %.3fG  insns %.3fG" % (
            case, leaf, d["cycles"] / 1e9, d["instructions"] / 1e9))
EOF
echo done
