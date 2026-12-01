#!/bin/sh
# On the device host as root: stop app-profile-start.sh TAG (by recorded
# PIDs) and write the perf samples as text: /root/ap-TAG.script with
# time, comm, tid, ip, sym, dso and dso offset.
# Usage: app-profile-stop.sh TAG
set -u
TAG=$1
date +%s.%N > /root/ap-$TAG.stop
perf=$(cat /root/ap-$TAG.perf.pid 2>/dev/null)
sampler=$(cat /root/ap-$TAG.sampler.pid 2>/dev/null)
[ -n "$sampler" ] && kill "$sampler" 2>/dev/null
if [ -n "$perf" ]; then
    kill -INT "$perf" 2>/dev/null
    for i in $(seq 1 60); do kill -0 "$perf" 2>/dev/null || break; sleep 1; done
fi
echo "stopped $(date +%T); perf log: $(tail -2 /root/ap-$TAG.perf.log | tr '\n' ' ')"
perf script -i /root/ap-$TAG.perf -F time,comm,tid,ip,sym,dso,dsoff > /root/ap-$TAG.script 2> /root/ap-$TAG.script.err
echo "samples $(wc -l < /root/ap-$TAG.script) thread rows $(wc -l < /root/ap-$TAG.threads.jsonl)"
# While the app still runs: perf maps, JIT code, AOT artifacts, Berberis log.
python3 /root/ap-capture.py "$TAG"
ls -la /root/ap-$TAG.* | awk '{print $5, $9}'
