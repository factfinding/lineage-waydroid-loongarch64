#!/bin/bash
# Guest system libraries in the system AOT store: stage the current test
# binary and library, run the device suite, then system-e2e.py (a test broker
# that compiles only the guest system libraries; an ARM64 program against it
# as root and as an app UID). Runs on the dev box from ~/aosp-la64 while the
# device is idle.
set -u
cd ~/aosp-la64
T=lineage-waydroid-loongarch64/tests/system-libs-20261122
L=logs/system-libs-20261122
mkdir -p $L
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in
*launcher3*) ;;
*) echo "device in use, not running: $top"; echo done; exit 0 ;;
esac
OUT=lineage-waydroid-23.2/out/target/product/waydroid_loongarch64
TB=$OUT/data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests
LIB=$OUT/system/lib64/libberberis_arm64.so
echo "test binary $(sha256sum $TB | cut -c1-8) library $(sha256sum $LIB | cut -c1-8)"
cp $LIB $L/libberberis_arm64.so
scp -q $TB la64-root:/root/berberis-la64-tests-sys
ssh la64-root "$LXC /system/bin/sh -c 'cat > /data/local/tmp/berberis-la64-tests-sys && chmod 0755 /data/local/tmp/berberis-la64-tests-sys' < /root/berberis-la64-tests-sys && rm /root/berberis-la64-tests-sys"
scp -q $LIB la64-root:/root/tg-dr.so
ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/tg-dr && cat > /data/local/tmp/tg-dr/libberberis_arm64.so && chmod 0644 /data/local/tmp/tg-dr/libberberis_arm64.so' < /root/tg-dr.so && rm /root/tg-dr.so"
ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp && ./berberis-la64-tests-sys > /data/local/tmp/system-suite.txt 2>&1'"
summary=$(ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  (PASSED|FAILED) \" /data/local/tmp/system-suite.txt | tail -2'")
echo "suite: $summary"
ssh la64-root "$LXC /system/bin/sh -c 'grep -E \"^.  FAILED  .\" /data/local/tmp/system-suite.txt | head -20'"
case "$summary" in *FAILED*|"") echo "suite failures: not running e2e"; echo done; exit 0 ;; esac
scp -q $T/system-e2e.py la64-root:/root/system-e2e.py
ssh la64-root "python3 /root/system-e2e.py start /root/p14-env.txt" 2>&1 | tee $L/e2e-start.txt
B=/data/app/p14-bench/contract/aarch64/scimark
for uid in 0 10100; do
    echo "uid $uid:"
    ssh la64-root "python3 /root/system-e2e.py run /root/p14-env.txt $uid $B fft 1024" 2>&1 | tee $L/e2e-run-$uid.txt
done
ssh la64-root "cp /home/noctis/.local/share/waydroid/data/local/tmp/sys-aot.log /root/sys-aot.log" && scp -q la64-root:/root/sys-aot.log $L/sys-aot.log
ssh la64-root "python3 /root/system-e2e.py stop"
echo done
