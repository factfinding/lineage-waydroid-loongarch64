#!/bin/bash
# Root on the device host: stage /root/replica in the container and print
# cycles, instructions and loads per iteration of every variant (3 runs each,
# median), pinned to CPU 2.
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
$LXC /system/bin/sh -c 'cat > /data/local/tmp/replica && chmod 0755 /data/local/tmp/replica' < /root/replica
N=${N:-300000000}
printf "%-10s %8s %8s %8s %8s %8s\n" variant cyc/it ins/it ld/it br/it IPC
for v in ${VARIANTS:-base noslot nopoll nostate noframe nolbt nogmem onlyslot onlystate onlylbt onlygmem min slotload slotreg onlyslotload onlyslotreg}; do
    best=""
    for r in 1 2 3; do
        perf stat -x, -e cycles,instructions,L1-dcache-loads,branches -o /root/replica-$v.csv -- \
            $LXC /system/bin/taskset 4 /data/local/tmp/replica $v $N > /dev/null 2>&1
        line=$(awk -F, -v n=$N '$3=="cycles"{c=$1} $3=="instructions"{i=$1} $3=="L1-dcache-loads"{l=$1} $3=="branches"{b=$1}
            END {printf "%.2f %.2f %.2f %.2f %.2f", c/n, i/n, l/n, b/n, i/c}' /root/replica-$v.csv)
        best="$best$line\n"
    done
    printf "%-10s " $v
    printf "$best" | sort -n | sed -n 2p | awk '{printf "%8s %8s %8s %8s %8s\n", $1, $2, $3, $4, $5}'
done
