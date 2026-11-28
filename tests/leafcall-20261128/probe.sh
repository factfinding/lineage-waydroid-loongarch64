#!/bin/bash
# Builds and runs leafprobe (sections c, n, s, l) with the candidate library,
# berberis.leaf_host_calls off and on. Dev box, from ~/aosp-la64, device idle.
set -u
cd ~/aosp-la64
L=logs/leafcall-20261128/${ROUND:-r1}
W=benchmark-workspace/build-vector
CC=lineage-waydroid-23.2/prebuilts/clang/host/linux-x86/clang-r563880c/bin/clang
$CC --target=aarch64-linux-android35 -march=armv8-a -mno-outline-atomics --sysroot=$W/sysroots/aarch64 \
    -B$W/sysroots/aarch64/usr/lib/aarch64-linux-android/35 -isystem $W/sysroots/aarch64/usr/include/aarch64-linux-android \
    -fPIE -pie -O2 -fno-builtin -U_FORTIFY_SOURCE logs/leafcall-20261128/leafprobe.c -o logs/leafcall-20261128/leafprobe-aarch64 || exit 1
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in *launcher3*) ;; *) echo "device in use: $top"; exit 0 ;; esac
scp -q logs/leafcall-20261128/leafprobe-aarch64 la64-root:/root/leaf-stage
ssh la64-root "$LXC /system/bin/sh -c 'mkdir -p /data/local/tmp/leafprobe && cat > /data/local/tmp/leafprobe/leafprobe && chmod 0755 /data/local/tmp/leafprobe/leafprobe' < /root/leaf-stage && rm /root/leaf-stage"
ENV="$(cat $L/bench.env) LD_LIBRARY_PATH=/data/local/tmp/tg-leaf"
for section in ${SECTIONS:-c n s l}; do
    for leaf in 0 1; do
        ssh la64-root "$LXC /system/bin/sh -c 'cd /data/local/tmp/leafprobe; /system/bin/taskset 5 /system/bin/env $ENV BERBERIS_LEAF_HOST_CALLS=$leaf /system/bin/berberis_program_runner_arm64 ./leafprobe $section > out.txt 2> err.txt; echo exit \$? >> out.txt; cat out.txt; cat err.txt >&2'" > $L/probe-$section-$leaf.txt 2> $L/probe-$section-$leaf.err
        echo "== $section leaf=$leaf: $(tr '\n' ';' < $L/probe-$section-$leaf.txt) [$(tr '\n' ' ' < $L/probe-$section-$leaf.err | cut -c1-120)]"
    done
    cmp -s $L/probe-$section-0.txt $L/probe-$section-1.txt && echo "   $section: identical" || echo "   $section: DIFFER"
done
