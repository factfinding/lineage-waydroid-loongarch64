#!/bin/bash
# After deploy.sh: the device suite (targeted leaf tests, then the full suite
# with the device properties, which now include berberis.leaf_host_calls=1)
# and leafprobe with the deployed library, once with the device properties and
# once with BERBERIS_LEAF_HOST_CALLS=0 (outputs must match each other and the
# candidate round tests/leafcall-20261128/r2/). Dev box, from ~/aosp-la64,
# device idle.
set -u
cd ~/aosp-la64
L=logs/deploy-20261129
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in *launcher3*) ;; *) echo "device in use, not running: $top"; exit 0 ;; esac
O=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64
T=$O/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
echo "test binary $(sha256sum $T | cut -c1-8)"
echo "container library $(ssh la64-root "$LXC /system/bin/sha256sum /system/lib64/libberberis_arm64.so" | cut -c1-8)"
scp -q $T la64-root:/root/leaf-stage
ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-leaf && chmod 0755 /data/local/tmp/berberis-la64-tests-leaf' < /root/leaf-stage && rm /root/leaf-stage"
ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp && ./berberis-la64-tests-leaf --gtest_filter=LeafHostCall*:HostBridgeBoundary* > leaf-targeted-after.txt 2>&1; grep -E \"^.  (PASSED|FAILED) \" leaf-targeted-after.txt'" | sed 's/^/targeted: /'
ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp && ./berberis-la64-tests-leaf > leaf-suite-after.txt 2>&1; grep -E \"^.  (PASSED|FAILED) \" leaf-suite-after.txt | tail -2; grep -E \"^.  FAILED  .\" leaf-suite-after.txt | head -20'" | sed 's/^/suite: /'
for mode in device off; do
    case $mode in device) env="" ;; off) env="BERBERIS_LEAF_HOST_CALLS=0" ;; esac
    for section in c n sl; do
        ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp/leafprobe; /system/bin/env $env /system/bin/berberis_program_runner_arm64 ./leafprobe $section > out.txt 2> err.txt; echo exit \$? >> out.txt; cat out.txt; cat err.txt >&2'" > $L/probe-$section-$mode.txt 2> $L/probe-$section-$mode.err
        echo "probe $section $mode: $(tr '\n' ';' < $L/probe-$section-$mode.txt) [$(tr '\n' ' ' < $L/probe-$section-$mode.err | cut -c1-120)]"
    done
done
for section in c n sl; do
    r2=lineage-waydroid-loongarch64/tests/leafcall-20261128/r2/probe-$section-1.txt
    cmp -s $L/probe-$section-device.txt $L/probe-$section-off.txt && cmp -s $L/probe-$section-device.txt $r2 \
        && echo "probe $section: identical (device, off, r2)" || echo "probe $section: DIFFER"
done
ssh la64-root "$LXC /system/bin/logcat -b crash -d | head -20" | sed 's/^/crash: /'
echo done
