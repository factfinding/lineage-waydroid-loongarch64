#!/bin/bash
# Read-only: sample AOT workers for a few minutes to see whether jobs finish or
# hit the 300 s RLIMIT_CPU, then list the largest and newest artifacts.
R=/home/noctis/.local/share/waydroid/data/misc/berberis-aot
HZ=$(getconf CLK_TCK)
cnt() { ls $R | grep -c '^[0-9a-f]\{64\}\.meta$'; }
echo "$(date +%T) published=$(cnt)"
for i in $(seq 1 ${1:-15}); do
    for p in $(pgrep -f 'berberis_aot_worker worker'); do
        cpu=$(awk -v hz=$HZ '{printf "%d", ($14+$15)/hz}' /proc/$p/stat 2>/dev/null)
        src=$(readlink /proc/$p/fd/9 2>/dev/null || readlink /proc/$p/fd/5 2>/dev/null)
        echo "$(date +%T) pid=$p cpu=$cpu ${src##*/data/app/}"
    done
    sleep 10
done
echo "$(date +%T) published=$(cnt)"
echo "largest artifacts (MiB, mtime):"
find $R -maxdepth 1 -name '*.aot' -printf '%s %TH:%TM\n' | sort -rn | head -8 | awk '{printf "  %.0f %s\n", $1/1048576, $2}'
echo "newest artifacts (MiB, mtime):"
find $R -maxdepth 1 -name '*.aot' -printf '%T@ %s %TH:%TM:%TS\n' | sort -rn | head -6 | awk '{printf "  %.1f %s\n", $2/1048576, $3}'
find $R -name '.building-*' -printf 'building %s %TH:%TM %p\n'
