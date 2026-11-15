#!/bin/bash
# Read-only snapshot of Berberis AOT progress on the device (runs as root).
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
date
waydroid status 2>/dev/null | grep -i container
cat /proc/loadavg
echo "== AOT processes (host view) =="
for p in $(pgrep -f 'berberis_aot'); do
    cmd=$(tr '\0' ' ' < /proc/$p/cmdline 2>/dev/null | cut -c1-120)
    st=$(awk '{print $3}' /proc/$p/stat 2>/dev/null)
    cpu=$(awk -v hz=$(getconf CLK_TCK) '{printf "%.0f", ($14+$15)/hz}' /proc/$p/stat 2>/dev/null)
    et=$(ps -o etimes= -p $p 2>/dev/null | tr -d ' ')
    pol=$(chrt -p $p 2>/dev/null | head -1 | sed 's/.*policy: //')
    echo "pid=$p state=$st cpu_s=$cpu elapsed_s=$et policy=$pol cmd=$cmd"
    for fd in /proc/$p/fd/*; do
        t=$(readlink $fd 2>/dev/null)
        case $t in /data/app/*|/system/*|/product/*|/vendor/*|/apex/*|/system_ext/*|*.so|*.apk|*staging*|*tmp*) echo "    fd -> $t" ;; esac
    done | sort -u | head -8
done
echo "== repository =="
R=/var/lib/waydroid/data/misc/berberis-aot
du -sh $R 2>/dev/null
find $R -type f 2>/dev/null | wc -l
echo "files modified in the last 3 h: $(find $R -type f -mmin -180 2>/dev/null | wc -l)"
echo "newest:"
find $R -type f -printf '%TY-%Tm-%Td %TH:%TM %s %P\n' 2>/dev/null | sort | tail -8
echo "== logcat (aot) =="
timeout 20 $LXC /system/bin/logcat -d 2>/dev/null | grep -iE 'berberis.?aot|BerberisAot' | tail -25
