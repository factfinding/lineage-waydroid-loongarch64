L="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
O=/root/gb-prof; mkdir -p $O
HP=$(pgrep -f '^com.primatelabs.parkdale$' | head -1)
AP=$(timeout 10 $L /system/bin/pidof com.primatelabs.parkdale)
echo "host pid $HP android pid $AP" | tee $O/pids
nohup perf record -F 999 -T -p $HP -o $O/gb.data > $O/perf.log 2>&1 < /dev/null &
echo $! > $O/perf.pid
sleep 3
date +%s.%N > $O/start
timeout 10 $L /system/bin/input tap 1502 303
sleep 6
timeout 30 $L /system/bin/screencap -p /data/local/tmp/gb.png
cp /home/noctis/.local/share/waydroid/data/local/tmp/gb.png /root/gb.png
cat $O/perf.log
