#!/bin/bash
# In the VM as root: with no input, sample the container state and
# waydroid.open_windows every 10 s for $1 seconds (default 100).
set -u
limit=${1:-100}
for ((t = 0; t <= limit; t += 10)); do
    s=$(lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH)
    w=-
    [ "$s" = RUNNING ] && w=$(timeout 5 waydroid shell getprop waydroid.open_windows | tr -d '\r')
    echo "$(date +%T) +${t}s $s open_windows=$w"
    [ "$s" = FROZEN ] && break
    sleep 10
done
