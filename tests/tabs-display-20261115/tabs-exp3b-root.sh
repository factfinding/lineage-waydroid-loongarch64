#!/bin/bash
# Experiment 3b, root part: trace the fds Sway receives from Android.
OUT=/home/noctis/tabs-exp3
sleep 30
pid=$(pgrep -f "sway -d -c /run/user/1000/tabs-exp-" | head -1)
echo "sway pid=$pid"
timeout 20 strace -f -yy -v -s 32 -e trace=recvmsg -p $pid -o $OUT/strace.txt
echo "recvmsg with fds: $(grep -c SCM_RIGHTS $OUT/strace.txt)"
grep -o "cmsg_data=\[[^]]*\]" $OUT/strace.txt | sort | uniq -c | sort -rn | head -12
echo "== import failures: $(grep -c 'Failed to import DMA-BUF' $OUT/sway.log)"
chown -R noctis: $OUT
