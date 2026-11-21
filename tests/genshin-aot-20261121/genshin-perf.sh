#!/bin/sh
# On the device host as root: 10 s of CPU samples of the running Genshin main
# process at 499 Hz, classified by where the code lives: version 2 AOT
# artifacts, JIT code (anonymous/memfd executable memory), native host
# libraries, the kernel. Read-only apart from /root/genshin-aot.perf.
pid=$(pgrep -f '^com.miHoYo.ys.bilibili$' | head -1)
echo "pid $pid"
perf record -F 499 -p $pid -o /root/genshin-aot.perf -- sleep 10 > /dev/null 2>&1
perf report -i /root/genshin-aot.perf --sort dso --stdio 2>/dev/null | grep -v '^#' | grep -v '^$' > /root/genshin-aot-dso.txt
awk '{p = $1; sub("%", "", p); d = $NF
      if (d ~ /berberis-aot\/.*\.aot/) k = "aot (version 2 artifacts)"
      else if (d ~ /memfd|anon|\[unknown\]|jit|berberis/) k = "jit and runtime code"
      else if (d ~ /kernel/) k = "kernel"
      else k = "native host libraries"
      t[k] += p} END {for (k in t) printf "%6.1f%%  %s\n", t[k], k}' /root/genshin-aot-dso.txt | sort -rn
echo "== top entries"
head -12 /root/genshin-aot-dso.txt | cut -c1-140
