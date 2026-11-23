#!/bin/bash
# Records what the Waydroid hwcomposer writes into Android's input pipes for
# 120 s (read-only: strace with a seccomp filter on write only). Root, device host.
pid=$(pgrep -f 'graphics.composer@2.1-service' | head -1)
echo "composer pid $pid"
fds=""
for f in /proc/$pid/fd/*; do
    target=$(readlink "$f")
    case "$target" in
    /dev/input/wl_*) n=${f##*/}; echo "fd $n -> $target"; fds="$fds,$n" ;;
    esac
done
fds=${fds#,}
[ -n "$fds" ] || { echo "no input pipes"; exit 1; }
rm -f /root/ptr-strace.txt
nohup timeout 120 strace -f --seccomp-bpf -tt -xx -s 256 -e trace=write -e write="$fds" \
    -p "$pid" -o /root/ptr-strace.txt > /dev/null 2>&1 < /dev/null &
echo "strace started for fds $fds"
