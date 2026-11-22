#!/bin/bash
# The guest system libraries ahead of applications set on: stage the current
# test binary and library, run the device suite, then system-e2e.py order.
# Runs on the dev box from ~/aosp-la64.
set -u
cd ~/aosp-la64
T=lineage-waydroid-loongarch64/tests/system-libs-20261122
L=logs/system-libs-20261122
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
OUT=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64
TB=$OUT/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
LIB=$OUT/system/lib64/libberberis_arm64.so
echo "test binary $(sha256sum $TB | cut -c1-8) library $(sha256sum $LIB | cut -c1-8)"
scp -q $TB la64-root:/root/berberis-la64-tests-sys
ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-sys && chmod 0755 /data/local/tmp/berberis-la64-tests-sys' < /root/berberis-la64-tests-sys && rm /root/berberis-la64-tests-sys"
scp -q $LIB la64-root:/root/tg-dr.so
ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/tg-dr && cat > /data/local/tmp/tg-dr/libberberis_arm64.so && chmod 0644 /data/local/tmp/tg-dr/libberberis_arm64.so' < /root/tg-dr.so && rm /root/tg-dr.so"
ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp && ./berberis-la64-tests-sys > /data/local/tmp/system-suite.txt 2>&1'"
summary=$(ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  (PASSED|FAILED) \" /data/local/tmp/system-suite.txt | tail -2'")
echo "suite: $summary"
ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  FAILED  .\" /data/local/tmp/system-suite.txt | head -20'"
case "$summary" in *FAILED*|"") echo "suite failures: not running the order test"; echo done; exit 0 ;; esac
scp -q $T/system-e2e.py la64-root:/root/system-e2e.py
ssh la64-root "python3 /root/system-e2e.py order /root/p14-env.txt; python3 /root/system-e2e.py stop"
echo done
