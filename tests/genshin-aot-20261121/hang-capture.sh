#!/bin/sh
# On the device host as root (user-approved 2026-11-21 18:55): start Genshin,
# watch whether it gets past loading libyuanshen.so (UnityMain appears), and
# if not after 90 s dump every thread's stack with debuggerd -b.
# Output: /root/genshin-hang-<tag>.txt (progress) and -stacks.txt.
tag=${1:-hang}
L="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
D=/home/noctis/.local/share/waydroid/data/data/com.miHoYo.ys.bilibili
out=/root/genshin-$tag.txt
: > $out
echo "aot_function_units=[$($L /system/bin/getprop berberis.aot_function_units)]" >> $out
$L /system/bin/am start -n com.miHoYo.ys.bilibili/com.miHoYo.GetMobileInfo.MainActivity >> $out 2>&1
sleep 5
cpid=$($L /system/bin/pidof com.miHoYo.ys.bilibili)
hpid=$(pgrep -f '^com.miHoYo.ys.bilibili$' | head -1)
echo "container pid $cpid host pid $hpid" >> $out
for i in 1 2 3 4 5 6; do
    sleep 15
    threads=$(ls /proc/$hpid/task 2>/dev/null | wc -l)
    unity=$(cat /proc/$hpid/task/*/comm 2>/dev/null | grep -c UnityMain)
    regions=$(wc -l < $D/perf-$cpid.map 2>/dev/null)
    cpu=$(ps -o time= -p $hpid 2>/dev/null)
    echo "t=$((5 + i * 15))s threads $threads UnityMain $unity jit_regions $regions cpu $cpu" >> $out
done
if [ "$(cat /proc/$hpid/task/*/comm 2>/dev/null | grep -c UnityMain)" = 0 ] && [ -d /proc/$hpid ]; then
    timeout 120 $L /system/bin/debuggerd -b $cpid > /root/genshin-$tag-stacks.txt 2>&1
    echo "stacks: $(wc -l < /root/genshin-$tag-stacks.txt) lines" >> $out
fi
cat $out
