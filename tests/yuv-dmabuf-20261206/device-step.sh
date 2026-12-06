#!/bin/bash
# On the device as root: one UI step in Android for the YUV checks. Runs
# `input $1..` (e.g. "keyevent 4", "tap 840 330"), waits 6 s, and saves
# SurfaceFlinger's screenshot to /root/yuv-dmabuf-20261206/step.png; prints
# the top activity, the number of YV12 buffers and whether the picture moves.
set -u
P=/var/lib/waydroid/lxc
a() { timeout 40 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
[ "$(lxc-info -P $P -n waydroid -sH)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1
[ $# -gt 0 ] && a input "$@"
sleep 6
x=$(a screencap 2>/dev/null | md5sum); sleep 1; y=$(a screencap 2>/dev/null | md5sum)
a screencap -p /data/local/tmp/step.png && a cat /data/local/tmp/step.png > /root/yuv-dmabuf-20261206/step.png
echo "top: $(a dumpsys activity activities 2>/dev/null | grep -m1 topResumedActivity | grep -o '[a-zA-Z.]*/[a-zA-Z.]*')"
echo "YV12 buffers: $(a dumpsys SurfaceFlinger 2>/dev/null | grep -c 'req fmt:842094169')"
echo "picture changing: $([ "$x" != "$y" ] && echo yes || echo no)"
