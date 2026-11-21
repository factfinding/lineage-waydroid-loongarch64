#!/system/bin/sh
# Inside the container: map the destroyed mutex of the FORTIFY message to its
# mapping. Copies /proc/PID/maps until the short guest run exits, then finds
# the mapping that contains the reported address.
D=/data/local/tmp
for attempt in 1 2 3 4 5; do
    start=$(date '+%m-%d %H:%M:%S.000')
    env ${LIB:+LD_LIBRARY_PATH=$LIB} /system/bin/berberis_program_runner_arm64 $D/libc_workout 300 > /dev/null 2> $D/fortify-err.txt &
    pid=$!
    while [ -d /proc/$pid ]; do
        cat /proc/$pid/maps > $D/fortify-maps.tmp 2>/dev/null && [ -s $D/fortify-maps.tmp ] &&
            mv $D/fortify-maps.tmp $D/fortify-maps.txt
        for t in /proc/$pid/task/*; do echo "$(basename $t) $(cat $t/comm 2>/dev/null)"; done \
            >> $D/fortify-comm.txt 2>/dev/null
    done
    wait $pid
    address=$(grep -o 'destroyed mutex (0x[0-9a-f]*)' $D/fortify-err.txt | grep -o '0x[0-9a-f]*')
    [ -n "$address" ] || { echo "attempt $attempt: no message"; continue; }
    echo "attempt $attempt: pid $pid address $address"
    logcat -d -v threadtime -T "$start" | grep -E "FORTIFY" | head -2
    sort -u $D/fortify-comm.txt | tail -6
    a=$(printf '%d' $address)
    while read range perms offset dev inode path; do
        lo=$(printf '%d' 0x${range%-*}); hi=$(printf '%d' 0x${range#*-})
        if [ $a -ge $lo ] && [ $a -lt $hi ]; then
            echo "in: $range $perms $offset $path (offset in mapping $(( a - lo )))"
        fi
    done < $D/fortify-maps.txt
    grep -n "libberberis_arm64" $D/fortify-maps.txt | head -8
    break
done
rm -f $D/fortify-comm.txt
