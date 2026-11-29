#!/bin/bash
# After deploy.sh, with the deployed library and the device properties (now
# including berberis.host_libm=1), no LD_LIBRARY_PATH:
#   - the host libm, leaf and host bridge tests, then the full suite (run in
#     the background on the device and polled);
#   - libmcmp (tests/libm-20261129): all 44 functions, then expf/powf through
#     their stubs (LIBMCMP_PLAIN); every result must equal the host libm's;
#   - insnmix libm, property on against BERBERIS_HOST_LIBM=0, scales 1 and 3;
#   - the crash buffer.
# Dev box, from ~/aosp-la64, device idle.
set -u
cd ~/aosp-la64
L=logs/deploy-20261129b
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
inside() {
    ssh la64-root "$LXC /system/bin/sh -c '$1'" < /dev/null
}
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null < /dev/null | grep -m1 topResumedActivity)
case "$top" in *launcher3*) ;; *) echo "device in use, not running: $top"; exit 0 ;; esac
O=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64
T=$O/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
echo "test binary $(sha256sum $T | cut -c1-8)"
echo "container library $(inside "sha256sum /system/lib64/libberberis_arm64.so" | cut -c1-8)"
echo "berberis.host_libm=[$(inside "getprop berberis.host_libm")]"
scp -q $T la64-root:/root/hl-stage
ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-hostlibm && chmod 0755 /data/local/tmp/berberis-la64-tests-hostlibm' < /root/hl-stage && rm /root/hl-stage" < /dev/null
inside "cd /data/local/tmp && ./berberis-la64-tests-hostlibm --gtest_filter=HostLibm*:LeafHostCall*:HostBridgeBoundary* > hl-targeted-after.txt 2>&1; grep -E \"^.  (PASSED|FAILED) \" hl-targeted-after.txt" | sed 's/^/targeted: /'
inside "cd /data/local/tmp && rm -f hl-suite-after.txt && (./berberis-la64-tests-hostlibm > hl-suite-after.txt 2>&1; echo SUITE_END \$? >> hl-suite-after.txt) < /dev/null > /dev/null 2>&1 &"
for i in $(seq 1 120); do
    sleep 30
    inside "grep -q SUITE_END /data/local/tmp/hl-suite-after.txt" && break
done
inside "grep -E \"^.  (PASSED|FAILED) |SUITE_END\" /data/local/tmp/hl-suite-after.txt | grep -v \" 1 test.\$\"; grep -E \"^.  FAILED  .\" /data/local/tmp/hl-suite-after.txt | head -20" | sed 's/^/suite: /' | tee $L/suite-after.txt
NAME=deployed-20261129b bash lineage-waydroid-loongarch64/tests/libm-20261129/libmcmp-round.sh > $L/libmcmp.log 2>&1
NAME=deployed-stubs-20261129b FUNCS="expf powf" GUEST_ENV="LIBMCMP_PLAIN=1" \
    bash lineage-waydroid-loongarch64/tests/libm-20261129/libmcmp-round.sh > $L/libmcmp-stubs.log 2>&1
cp logs/libmcmp-20261129/deployed-20261129b.txt $L/libmcmp.txt
cp logs/libmcmp-20261129/deployed-stubs-20261129b.txt $L/libmcmp-stubs.txt
echo "libmcmp: $(grep -hv "^#" $L/libmcmp.txt $L/libmcmp-stubs.txt | grep -c " 0 differ .*both nan, other bits 0; inputs differ 0)") of $(grep -hv "^#" $L/libmcmp.txt $L/libmcmp-stubs.txt | grep -c inputs) runs identical"
grep -hv "^#" $L/libmcmp.txt $L/libmcmp-stubs.txt | grep -v " 0 differ .*both nan, other bits 0; inputs differ 0)" | head -10
cat > $L/stat.sh <<EOF
for env in "" "BERBERIS_HOST_LIBM=0"; do
    for s in 1 3; do
        perf stat -x, -e cycles,instructions -o /root/hlstat.csv -- $LXC /system/bin/taskset 5 /system/bin/env \$env /system/bin/berberis_program_runner_arm64 /data/local/tmp/smoke/aarch64/bin/insnmix libm \$s > /root/hlstat.out 2>&1
        echo "libm env=[\$env] scale=\$s \$(grep -v '^#' /root/hlstat.csv | awk -F, 'NF>2{printf "%s=%s ", \$3, \$1}')"
    done
done
EOF
scp -q $L/stat.sh la64-root:/root/hlstat.sh
ssh la64-root "bash /root/hlstat.sh" < /dev/null | tee $L/perf-stat.txt
python3 - $L/perf-stat.txt <<'EOF'
import re, sys
rows = {}
for line in open(sys.argv[1]):
    m = re.match(r"libm env=\[(.*)\] scale=(\d) cycles=(\d+) instructions=(\d+)", line)
    if m:
        rows[(m.group(1), m.group(2))] = (int(m.group(3)), int(m.group(4)))
for env in ("", "BERBERIS_HOST_LIBM=0"):
    if (env, "1") in rows and (env, "3") in rows:
        n = 2 * 3 * 5e6
        c = (rows[(env, "3")][0] - rows[(env, "1")][0]) / n
        i = (rows[(env, "3")][1] - rows[(env, "1")][1]) / n
        print("insnmix libm %-22s %6.1f cycles/iter %6.1f insns/iter" % (env or "(device properties)", c, i))
EOF
inside "logcat -b crash -d | head -20" | sed 's/^/crash: /'
echo done
