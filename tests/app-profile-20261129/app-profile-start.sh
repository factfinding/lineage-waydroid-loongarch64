#!/bin/sh
# On the device host as root: start sampling every process of PACKAGE until
# app-profile-stop.sh TAG. Read-only for the app; writes /root/ap-TAG.*.
#   - perf record at 499 Hz with timestamps (all threads of the processes);
#   - every 200 ms: each thread's state (R/S/D...) and CPU ticks, and the
#     process's read/write bytes (/proc/PID/io).
# Usage: app-profile-start.sh PACKAGE TAG
set -eu
PKG=$1
TAG=$2
case "$TAG" in *[!A-Za-z0-9_-]*) echo "bad tag"; exit 1 ;; esac
pids=$(ps -eo pid=,args= | awk -v p="$PKG" '$2 == p || index($2, p ":") == 1 {print $1}')
[ -n "$pids" ] || { echo "no process of $PKG"; exit 1; }
main=$(ps -eo pid=,args= | awk -v p="$PKG" '$2 == p {print $1; exit}')
echo "processes $(echo $pids | tr ' ' ',') main $main"
echo "$PKG $main $(echo $pids | tr ' ' ',')" > /root/ap-$TAG.pids
nohup perf record -F 499 -T -p "$(echo $pids | tr ' ' ',')" -o /root/ap-$TAG.perf \
    > /root/ap-$TAG.perf.log 2>&1 < /dev/null &
echo $! > /root/ap-$TAG.perf.pid
cat > /root/ap-$TAG.sampler.py <<'EOF'
import json, os, sys, time
main, out = sys.argv[1], sys.argv[2]
with open(out, "w") as f:
    while os.path.exists("/proc/" + main):
        now = time.monotonic()
        rows = []
        for tid in os.listdir("/proc/%s/task" % main):
            try:
                st = open("/proc/%s/task/%s/stat" % (main, tid)).read()
            except OSError:
                continue
            v = st[st.rfind(")") + 2:].split()
            rows.append([tid, st[st.find("(") + 1:st.rfind(")")], v[0], int(v[11]) + int(v[12])])
        io = {}
        try:
            for line in open("/proc/%s/io" % main):
                k, x = line.split(":")
                io[k] = int(x)
        except OSError:
            pass
        f.write(json.dumps({"t": now, "threads": rows, "io": io}) + "\n")
        f.flush()
        time.sleep(max(0, 0.2 - (time.monotonic() - now)))
EOF
nohup python3 /root/ap-$TAG.sampler.py "$main" /root/ap-$TAG.threads.jsonl > /root/ap-$TAG.sampler.log 2>&1 < /dev/null &
echo $! > /root/ap-$TAG.sampler.pid
sleep 1
echo "perf $(cat /root/ap-$TAG.perf.pid) sampler $(cat /root/ap-$TAG.sampler.pid) started $(date +%T)"
date +%s.%N > /root/ap-$TAG.start
