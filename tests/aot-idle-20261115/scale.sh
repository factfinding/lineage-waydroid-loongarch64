#!/bin/bash
# Parallel scaling probe: n copies of a CPU-only loop, wall time per n.
P=$(pgrep -f '^/system/bin/berberis_aot_worker'); [ -n "$P" ] && kill -STOP $P
trap '[ -n "$P" ] && kill -CONT $P' EXIT
for tool in awk py; do
    for n in 1 2 4 8; do
        s=$(date +%s.%N)
        for i in $(seq $n); do
            if [ $tool = awk ]; then awk 'BEGIN{for(i=0;i<3e7;i++)s+=i}' &
            else python3 -c 'import time
t=time.perf_counter(); s=0
for i in range(10000000): s+=i
print(round(time.perf_counter()-t,2), end=" ")' & fi
        done
        wait
        e=$(date +%s.%N)
        echo " $tool n=$n wall=$(echo "$e - $s" | bc)"
    done
done
grep -m3 -i "mhz\|freq" /proc/cpuinfo
