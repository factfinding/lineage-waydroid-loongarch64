#!/bin/bash
# Builds libmcmp for aarch64 and loongarch64, stages both in the container
# and, for every function (or $FUNCS), pipes the translated guest run
# (berberis_program_runner_arm64 with the device properties, plus $GUEST_ENV)
# into the native comparison. Dev box, from ~/aosp-la64, while the device is
# idle. Output: logs/libmcmp-20261129/${NAME:-device}.txt
set -u
cd ~/aosp-la64
L=logs/libmcmp-20261129
T=lineage-waydroid-loongarch64/tests/libm-20261129
mkdir -p $L
W=benchmark-workspace/build-vector
CC=lineage-waydroid-23.2/prebuilts/clang/host/linux-x86/clang-r563880c/bin/clang
FLAGS="-fPIE -pie -O2 -ffp-contract=off -fno-builtin -Wall"
$CC --target=aarch64-linux-android35 -march=armv8-a -mno-outline-atomics --sysroot=$W/sysroots/aarch64 \
    -B$W/sysroots/aarch64/usr/lib/aarch64-linux-android/35 -isystem $W/sysroots/aarch64/usr/include/aarch64-linux-android \
    -L$W/sysroots/aarch64/usr/lib/aarch64-linux-android/35 $FLAGS $T/libmcmp.c -o $L/libmcmp-aarch64 -lm -ldl || exit 1
$CC --target=loongarch64-linux-android10000 -march=loongarch64 -mabi=lp64d --sysroot=$W/sysroots/loongarch64 \
    -B$W/sysroots/loongarch64/usr/lib/loongarch64-linux-android/10000 -isystem $W/sysroots/loongarch64/usr/include/loongarch64-linux-android \
    -L$W/sysroots/loongarch64/usr/lib/loongarch64-linux-android/10000 $FLAGS $T/libmcmp.c -o $L/libmcmp-loongarch64 -lm -ldl || exit 1
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in *launcher3*) ;; *) echo "device in use, not running: $top"; exit 0 ;; esac
for arch in aarch64 loongarch64; do
    scp -q $L/libmcmp-$arch la64-root:/root/libmcmp-stage
    ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/libmcmp && cat > /data/local/tmp/libmcmp/libmcmp-$arch && chmod 0755 /data/local/tmp/libmcmp/libmcmp-$arch' < /root/libmcmp-stage && rm /root/libmcmp-stage"
done
OUT=$L/${NAME:-device}.txt
{
    echo "# libmcmp $(sha256sum $T/libmcmp.c | cut -c1-8), guest env [${GUEST_ENV:-}]"
    ssh la64-root "$LXC /system/bin/sh -c 'sha256sum /system/lib64/libm.so /system/lib64/arm64/libm.so /system/lib64/libberberis_arm64.so'" | sed 's/^/# /'
    echo "# errno, guest:"
    ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp/libmcmp && /system/bin/env ${GUEST_ENV:-} /system/bin/berberis_program_runner_arm64 ./libmcmp-aarch64 errno'" | sed 's/^/#   /'
    echo "# errno, host:"
    ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp/libmcmp && ./libmcmp-loongarch64 errno'" | sed 's/^/#   /'
} > $OUT
cat $OUT
for f in ${FUNCS:-$(ssh la64-root "$LXC /data/local/tmp/libmcmp/libmcmp-loongarch64 list")}; do
    start=$(date +%s)
    timeout 1200 ssh -o ServerAliveInterval=15 la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp/libmcmp && /system/bin/env ${GUEST_ENV:-} /system/bin/berberis_program_runner_arm64 ./libmcmp-aarch64 gen $f | ./libmcmp-loongarch64 cmp $f; echo \"  exit \$?\"'" < /dev/null > $L/one.txt 2>&1
    grep -v "^  exit 0$" $L/one.txt | sed "s/\$/ [$(( $(date +%s) - start )) s]/;s/^\(  .*\) \[[0-9]* s\]$/\1/" | tee -a $OUT
done
echo done
