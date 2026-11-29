#!/bin/bash
# After deploy.sh, with the deployed library and the device properties (now
# including berberis.unread_destination=1, berberis.known_zero_upper=1 and
# berberis.region_optimization=1), no LD_LIBRARY_PATH:
#   - the stale-upper, optimizer, recovery and keyed-switch tests, then the
#     full suite (started under timeout in the background on the device and
#     polled);
#   - insnmix fp_add_mul and fp_convert, properties on against
#     BERBERIS_UNREAD_DESTINATION=0 BERBERIS_KNOWN_ZERO_UPPER=0, and bitfield
#     against BERBERIS_REGION_OPTIMIZATION=0, scales 1 and 3 (JIT hot regions);
#   - the crash buffer.
# Dev box, from ~/aosp-la64, device idle.
set -u
cd ~/aosp-la64
L=logs/deploy-20261129e
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
inside() {
    timeout ${2:-900} ssh la64-root "$LXC /system/bin/sh -c '$1'" < /dev/null
}
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null < /dev/null | grep -m1 topResumedActivity)
case "$top" in *launcher3*) ;; *) echo "device in use, not running: $top"; exit 0 ;; esac
O=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64
T=$O/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
echo "test binary $(sha256sum $T | cut -c1-8)"
echo "container library $(inside "sha256sum /system/lib64/libberberis_arm64.so" | cut -c1-8)"
for p in unread_destination known_zero_upper region_optimization; do
    echo "berberis.$p=[$(inside "getprop berberis.$p")]"
done
scp -q $T la64-root:/root/pe-stage
ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-cand && chmod 0755 /data/local/tmp/berberis-la64-tests-cand' < /root/pe-stage && rm /root/pe-stage" < /dev/null
F="NativeFpTest.KnownZeroUpper*:NativeFpTest.LazyFpUpper*:UnifiedIRTest.*:UnifiedNativeTest.LazyFpUpper*:UnifiedNativeTest.DataRecovery*:RegisterAllocationQuality.SwitchesDisabledByDefaultAndKeyedSeparately"
inside "cd /data/local/tmp && ./berberis-la64-tests-cand --gtest_filter=$F > pe-targeted-after.txt 2>&1; grep -E \"^.  (PASSED|FAILED) \" pe-targeted-after.txt | grep -v \" 1 test.\$\"" 3600 | sed 's/^/targeted: /'
inside "cd /data/local/tmp && rm -f pe-suite-after.txt && (./berberis-la64-tests-cand > pe-suite-after.txt 2>&1; echo SUITE_END \$? >> pe-suite-after.txt) < /dev/null > /dev/null 2>&1 &" 60
for i in $(seq 1 120); do
    sleep 30
    inside "grep -q SUITE_END /data/local/tmp/pe-suite-after.txt" 60 && break
done
{
    inside "grep -E \"^.  (PASSED|FAILED) |SUITE_END\" /data/local/tmp/pe-suite-after.txt | grep -v \" 1 test.\$\"" 60
    inside "grep -E \"^.  FAILED  .\" /data/local/tmp/pe-suite-after.txt | head -20" 60
} | sed 's/^/suite: /' | tee $L/suite-after.txt
cat > $L/stat.sh <<EOF
run() {
    perf stat -x, -e cycles,instructions -o /root/pestat.csv -- $LXC /system/bin/taskset 5 /system/bin/env \$2 /system/bin/berberis_program_runner_arm64 /data/local/tmp/smoke/aarch64/bin/insnmix \$1 \$3 > /root/pestat.out 2>&1
    echo "\$1 env=[\$2] scale=\$3 \$(grep -v '^#' /root/pestat.csv | awk -F, 'NF>2{printf "%s=%s ", \$3, \$1}')"
}
for s in 1 3; do
    for c in fp_add_mul fp_convert; do
        run \$c "" \$s
        run \$c "BERBERIS_UNREAD_DESTINATION=0 BERBERIS_KNOWN_ZERO_UPPER=0" \$s
    done
    run bitfield "" \$s
    run bitfield "BERBERIS_REGION_OPTIMIZATION=0" \$s
done
EOF
scp -q $L/stat.sh la64-root:/root/pestat.sh
ssh la64-root "bash /root/pestat.sh" < /dev/null | tee $L/perf-stat.txt
python3 - $L/perf-stat.txt <<'EOF'
import re, sys
rows = {}
for line in open(sys.argv[1]):
    m = re.match(r"(\S+) env=\[(.*)\] scale=(\d) cycles=(\d+) instructions=(\d+)", line)
    if m:
        rows[(m.group(1), m.group(2), m.group(3))] = (int(m.group(4)), int(m.group(5)))
for case, on, off in (("fp_add_mul", "", "BERBERIS_UNREAD_DESTINATION=0 BERBERIS_KNOWN_ZERO_UPPER=0"),
                      ("fp_convert", "", "BERBERIS_UNREAD_DESTINATION=0 BERBERIS_KNOWN_ZERO_UPPER=0"),
                      ("bitfield", "", "BERBERIS_REGION_OPTIMIZATION=0")):
    kernel = {}
    for env in (on, off):
        if (case, env, "1") in rows and (case, env, "3") in rows:
            kernel[env] = [rows[(case, env, "3")][i] - rows[(case, env, "1")][i] for i in (0, 1)]
    if len(kernel) == 2:
        a, b = kernel[on], kernel[off]
        print("insnmix %-11s cycles on/off %.3f (%.3fG / %.3fG), instructions %.3f" %
              (case, a[0] / b[0], a[0] / 1e9, b[0] / 1e9, a[1] / b[1]))
EOF
inside "logcat -b crash -d | head -20" 60 | sed 's/^/crash: /'
echo done
