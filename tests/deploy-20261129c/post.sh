#!/bin/bash
# After deploy.sh, with the deployed library and the device properties (now
# including berberis.lazy_fp_upper=1), no LD_LIBRARY_PATH:
#   - the lazy upper, recovery and keyed-switch tests, then the full suite
#     (started under timeout in the background on the device and polled);
#   - insnmix fp_compare and fp_convert, property on against
#     BERBERIS_LAZY_FP_UPPER=0, scales 1 and 3 (JIT hot regions);
#   - the crash buffer.
# Dev box, from ~/aosp-la64, device idle.
set -u
cd ~/aosp-la64
L=logs/deploy-20261129c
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
echo "berberis.lazy_fp_upper=[$(inside "getprop berberis.lazy_fp_upper")]"
scp -q $T la64-root:/root/lu-stage
ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-cand && chmod 0755 /data/local/tmp/berberis-la64-tests-cand' < /root/lu-stage && rm /root/lu-stage" < /dev/null
F="NativeFpTest.LazyFpUpper*:NativeFpTest.DisabledByDefaultAndKeyedSeparately:UnifiedNativeTest.LazyFpUpper*:UnifiedNativeTest.DataRecovery*:RecoveryTable*:RecoveryMap*:RegisterAllocationQuality.SwitchesDisabledByDefaultAndKeyedSeparately"
inside "cd /data/local/tmp && ./berberis-la64-tests-cand --gtest_filter=$F > lu-targeted-after.txt 2>&1; grep -E \"^.  (PASSED|FAILED) \" lu-targeted-after.txt" 3600 | sed 's/^/targeted: /'
inside "cd /data/local/tmp && rm -f lu-suite-after.txt && (./berberis-la64-tests-cand > lu-suite-after.txt 2>&1; echo SUITE_END \$? >> lu-suite-after.txt) < /dev/null > /dev/null 2>&1 &" 60
for i in $(seq 1 120); do
    sleep 30
    inside "grep -q SUITE_END /data/local/tmp/lu-suite-after.txt" 60 && break
done
{
    inside "grep -E \"^.  (PASSED|FAILED) |SUITE_END\" /data/local/tmp/lu-suite-after.txt | grep -v \" 1 test.\$\"" 60
    inside "grep -E \"^.  FAILED  .\" /data/local/tmp/lu-suite-after.txt | head -20" 60
} | sed 's/^/suite: /' | tee $L/suite-after.txt
cat > $L/stat.sh <<EOF
for c in fp_compare fp_convert; do
    for env in "" "BERBERIS_LAZY_FP_UPPER=0"; do
        for s in 1 3; do
            perf stat -x, -e cycles,instructions -o /root/lustat.csv -- $LXC /system/bin/taskset 5 /system/bin/env \$env /system/bin/berberis_program_runner_arm64 /data/local/tmp/smoke/aarch64/bin/insnmix \$c \$s > /root/lustat.out 2>&1
            echo "\$c env=[\$env] scale=\$s \$(grep -v '^#' /root/lustat.csv | awk -F, 'NF>2{printf "%s=%s ", \$3, \$1}')"
        done
    done
done
EOF
scp -q $L/stat.sh la64-root:/root/lustat.sh
ssh la64-root "bash /root/lustat.sh" < /dev/null | tee $L/perf-stat.txt
python3 - $L/perf-stat.txt <<'EOF'
import re, sys
rows = {}
for line in open(sys.argv[1]):
    m = re.match(r"(\S+) env=\[(.*)\] scale=(\d) cycles=(\d+) instructions=(\d+)", line)
    if m:
        rows[(m.group(1), m.group(2), m.group(3))] = (int(m.group(4)), int(m.group(5)))
for case in ("fp_compare", "fp_convert"):
    kernel = {}
    for env in ("", "BERBERIS_LAZY_FP_UPPER=0"):
        if (case, env, "1") in rows and (case, env, "3") in rows:
            kernel[env] = [rows[(case, env, "3")][i] - rows[(case, env, "1")][i] for i in (0, 1)]
    if len(kernel) == 2:
        on, off = kernel[""], kernel["BERBERIS_LAZY_FP_UPPER=0"]
        print("insnmix %-10s cycles on/off %.3f (%.3fG / %.3fG), instructions %.3f" %
              (case, on[0] / off[0], on[0] / 1e9, off[0] / 1e9, on[1] / off[1]))
EOF
inside "logcat -b crash -d | head -20" 60 | sed 's/^/crash: /'
echo done
