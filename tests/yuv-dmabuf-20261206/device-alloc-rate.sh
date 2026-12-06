#!/bin/bash
# On the device as root, read-only: gralloc allocations per 5 s since the
# YV12 episode started (the allocator logs each one), allocations during 20 s
# of steady playback now, and the processes of the two mmap failures.
P=/var/lib/waydroid/lxc
a() { timeout 40 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
a logcat -d -v time > /root/yuv-dmabuf-20261206/alloc-log.txt
L=/root/yuv-dmabuf-20261206/alloc-log.txt
echo "== allocations per 5 s from 14:54:00"
grep 'GBM-MESA-WRAPPER' $L | awk '$2 >= "14:54:00" {split($2, t, ":"); s = int(t[3] / 5) * 5; printf "%s:%s:%02d\n", t[1], t[2], s}' | uniq -c | head -40
echo "== now, 20 s of playback"
m=$(a date '+%m-%d %H:%M:%S.000')
sleep 20
echo "allocations: $(a logcat -d -v time -T "$m" | grep -c 'GBM-MESA-WRAPPER')"
echo "top: $(a dumpsys activity activities 2>/dev/null | grep -m1 topResumedActivity | grep -o '[a-zA-Z.]*/[a-zA-Z.]*')"
echo "== mmap failures"
for pid in 3244 5421; do
    echo "-- pid $pid"
    grep "( *$pid)" $L | head -3 | cut -c1-200
    grep "( *$pid)" $L | grep -E 'F/|E/' | tail -4 | cut -c1-200
done
