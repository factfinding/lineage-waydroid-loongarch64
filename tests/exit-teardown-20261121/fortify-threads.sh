#!/system/bin/sh
# Inside the container: which thread of a guest program prints the FORTIFY
# destroyed-mutex message, and when (threads listed mid-run).
start=$(date '+%m-%d %H:%M:%S.000')
/system/bin/berberis_program_runner_arm64 /data/local/tmp/libc_workout ${1:-20000} > /dev/null 2> /data/local/tmp/fortify-err.txt &
pid=$!
sleep 1
echo "== threads of $pid at 1 s"
for t in /proc/$pid/task/*; do echo "$(basename $t) $(cat $t/comm)"; done
wait $pid
echo "exit=$?"
cat /data/local/tmp/fortify-err.txt | grep -v '^[0-9]*$' | tail -3
echo "== logcat"
logcat -d -v threadtime -T "$start" | grep -E "FORTIFY|destroyed" | head -5
