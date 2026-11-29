#!/bin/bash
# After deploy.sh, with the deployed library and the device properties (now
# including berberis.pc_relative_addresses=1 and berberis.native_ties_away=1),
# no LD_LIBRARY_PATH:
#   - the PC-relative, ties-away, recovery and keyed-switch tests, then the
#     full suite (started under timeout in the background on the device and
#     polled);
#   - insnmix libc_memcpy (a PLT stub per call), property on against
#     BERBERIS_PC_RELATIVE_ADDRESSES=0, and libm with the guest libm
#     (BERBERIS_HOST_LIBM=0), property on against BERBERIS_NATIVE_TIES_AWAY=0,
#     scales 1 and 3 (JIT hot regions);
#   - the crash buffer.
# Dev box, from ~/aosp-la64, device idle.
set -u
cd ~/aosp-la64
L=logs/deploy-20261129d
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
for p in pc_relative_addresses native_ties_away; do
    echo "berberis.$p=[$(inside "getprop berberis.$p")]"
done
scp -q $T la64-root:/root/pd-stage
ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-cand && chmod 0755 /data/local/tmp/berberis-la64-tests-cand' < /root/pd-stage && rm /root/pd-stage" < /dev/null
F="UnifiedNativeTest.PcRelative*:UnifiedNativeTest.FoldPcRelative*:PersistentCodeCacheTest.PcRelative*:NativeFpTest.ConvertRound*:NativeFpTest.DisabledByDefaultAndKeyedSeparately:UnifiedNativeTest.DataRecovery*:RegisterAllocationQuality.SwitchesDisabledByDefaultAndKeyedSeparately"
inside "cd /data/local/tmp && ./berberis-la64-tests-cand --gtest_filter=$F > pd-targeted-after.txt 2>&1; grep -E \"^.  (PASSED|FAILED) \" pd-targeted-after.txt | grep -v \" 1 test.\$\"" 3600 | sed 's/^/targeted: /'
inside "cd /data/local/tmp && rm -f pd-suite-after.txt && (./berberis-la64-tests-cand > pd-suite-after.txt 2>&1; echo SUITE_END \$? >> pd-suite-after.txt) < /dev/null > /dev/null 2>&1 &" 60
for i in $(seq 1 120); do
    sleep 30
    inside "grep -q SUITE_END /data/local/tmp/pd-suite-after.txt" 60 && break
done
{
    inside "grep -E \"^.  (PASSED|FAILED) |SUITE_END\" /data/local/tmp/pd-suite-after.txt | grep -v \" 1 test.\$\"" 60
    inside "grep -E \"^.  FAILED  .\" /data/local/tmp/pd-suite-after.txt | head -20" 60
} | sed 's/^/suite: /' | tee $L/suite-after.txt
cat > $L/stat.sh <<EOF
run() {
    perf stat -x, -e cycles,instructions -o /root/pdstat.csv -- $LXC /system/bin/taskset 5 /system/bin/env \$2 /system/bin/berberis_program_runner_arm64 /data/local/tmp/smoke/aarch64/bin/insnmix \$1 \$3 > /root/pdstat.out 2>&1
    echo "\$1 env=[\$2] scale=\$3 \$(grep -v '^#' /root/pdstat.csv | awk -F, 'NF>2{printf "%s=%s ", \$3, \$1}')"
}
for s in 1 3; do
    run libc_memcpy "" \$s
    run libc_memcpy "BERBERIS_PC_RELATIVE_ADDRESSES=0" \$s
    run libm "BERBERIS_HOST_LIBM=0" \$s
    run libm "BERBERIS_HOST_LIBM=0 BERBERIS_NATIVE_TIES_AWAY=0" \$s
done
EOF
scp -q $L/stat.sh la64-root:/root/pdstat.sh
ssh la64-root "bash /root/pdstat.sh" < /dev/null | tee $L/perf-stat.txt
python3 - $L/perf-stat.txt <<'EOF'
import re, sys
rows = {}
for line in open(sys.argv[1]):
    m = re.match(r"(\S+) env=\[(.*)\] scale=(\d) cycles=(\d+) instructions=(\d+)", line)
    if m:
        rows[(m.group(1), m.group(2), m.group(3))] = (int(m.group(4)), int(m.group(5)))
for case, on, off in (("libc_memcpy", "", "BERBERIS_PC_RELATIVE_ADDRESSES=0"),
                      ("libm", "BERBERIS_HOST_LIBM=0", "BERBERIS_HOST_LIBM=0 BERBERIS_NATIVE_TIES_AWAY=0")):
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
