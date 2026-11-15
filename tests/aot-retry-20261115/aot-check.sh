#!/bin/bash
# Read-only AOT progress check after the 18:15 deployment (root on the device).
R=/home/noctis/.local/share/waydroid/data/misc/berberis-aot
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
HZ=$(getconf CLK_TCK)
date +%T; uptime; waydroid status 2>/dev/null | grep -i container
echo "published system artifacts: $(ls $R | grep -c '^[0-9a-f]\{64\}\.meta$')"
echo "artifact bytes: $(find $R -maxdepth 1 -name '*.aot' -printf '%s\n' | awk '{s+=$1} END {printf "%.1f GiB", s/2^30}')"
echo "published per 30 min since 18:15:"
find $R -maxdepth 1 -name '*.meta' -newermt '2026-11-15 18:15' -printf '%TH:%TM\n' | awk -F: '{ printf "%s:%02d\n", $1, int($2/30)*30 }' | sort | uniq -c | tr '\n' ' '; echo
echo "largest artifacts (MiB, mtime):"
find $R -maxdepth 1 -name '*.aot' -printf '%s %TH:%TM\n' | sort -rn | head -6 | awk '{printf "  %.0f %s\n", $1/1048576, $2}'
echo "failure records:"
for f in $(ls $R | grep '\.fail$'); do echo "  $f: $(tail -n +2 $R/$f | tr '\n' ' ')"; done
echo "private directories:"
for d in $R/private-*; do echo "  ${d##*/private-} $(ls $d | grep -c '\.aot$') artifacts $(du -sh $d | cut -f1)"; done
echo "workers:"
for p in $(pgrep -f 'berberis_aot_worker worker'); do
    cpu=$(awk -v hz=$HZ '{printf "%d", ($14+$15)/hz}' /proc/$p/stat)
    args=$(tr '\0' ' ' < /proc/$p/cmdline | awk '{print $NF}')
    src=$(readlink /proc/$p/fd/9 2>/dev/null || readlink /proc/$p/fd/5 2>/dev/null)
    echo "  pid=$p cpu=${cpu}s budget=${args}s ${src##*/data/app/}"
done
echo "logcat:"
timeout 20 $LXC /system/bin/logcat -d 2>/dev/null | grep -E 'berberis-aot: (reconciled|compile of|private compile)' | tail -12
