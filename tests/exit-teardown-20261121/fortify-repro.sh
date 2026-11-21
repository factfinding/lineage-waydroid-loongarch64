#!/system/bin/sh
# Inside the container: run libc_workout with the deployed library and report
# who prints the FORTIFY destroyed-mutex message (pid/tid from logcat, the
# exit status, any tombstone).
start=$(date '+%m-%d %H:%M:%S.000')
/system/bin/sh -c 'echo pid=$$ >&2; exec /system/bin/berberis_program_runner_arm64 /data/local/tmp/libc_workout 300' \
    > /data/local/tmp/fortify-out.txt 2> /data/local/tmp/fortify-err.txt
echo "exit=$?"
cat /data/local/tmp/fortify-err.txt
echo "== logcat since $start"
logcat -d -v threadtime -T "$start" | grep -i -E "fortify|destroyed|libc  |DEBUG|berberis_program" | head -20
echo "== crash buffer"
logcat -b crash -d -v threadtime -T "$start" | head -30
