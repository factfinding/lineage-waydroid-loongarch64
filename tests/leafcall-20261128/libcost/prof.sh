#!/bin/bash
# Whole-run profiles of insnmix libc_memcpy and libm as JIT code with the
# deployed library and properties (no LD_LIBRARY_PATH), staged in
# /data/local/tmp/smoke. Dev box, from ~/aosp-la64, while the device is idle.
set -u
cd ~/aosp-la64
L=logs/libcost-20261128
B=lineage-waydroid-loongarch64/scripts/run-native-translation-bench.py
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
top=$(ssh la64-root "timeout 20 $LXC /system/bin/dumpsys activity activities" 2>/dev/null | grep -m1 topResumedActivity)
case "$top" in *launcher3*) ;; *) echo "device in use, not running: $top"; exit 0 ;; esac
python3 -c "import runpy; print('\n'.join(runpy.run_path('$B')['ENV'] + ['BERBERIS_PROFILING=1']))" > $L/deployed.env
scp -q $L/deployed.env la64-root:/root/deployed.env
scp -q lineage-waydroid-loongarch64/tests/p14-20261121/p14-prof.py la64-root:/root/
for c in libc_memcpy libm; do
    for arch in native translated; do
        if [ $arch = native ]; then
            t=$( { /usr/bin/time -f %e ssh la64-root "$LXC /system/bin/taskset 5 /data/local/tmp/smoke/loongarch64/bin/insnmix $c 1" > /dev/null; } 2>&1 )
            echo "$c native wall ${t} s (with ssh)"
            continue
        fi
        ssh la64-root "rm -rf /root/lc && python3 /root/p14-prof.py /root/lc /root/deployed.env 5 0.5 /data/local/tmp/smoke/aarch64/bin/insnmix $c 1" | tail -1 | sed "s/^/$c: /"
        rm -rf $L/$c; mkdir -p $L/$c
        ssh la64-root "cd /root/lc && tar -cf - regions.json maps.txt samples.txt code.bin stdout.txt stderr.txt" 2>/dev/null | tar -xf - -C $L/$c 2>/dev/null
    done
done
