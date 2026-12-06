#!/bin/bash
# On the device as root: with the YUV plane composer in the vendor overlay,
# repeat the 13:57 path in Hongguo: open the series player from the home
# feed ("观看完整漫剧" bar), wait 30 s, go back, wait 40 s, and watch the
# composer pid, YUV imports and KWin errors.
set -u
P=/var/lib/waydroid/lxc
D=/root/yuv-dmabuf-20261206
O=$D/run2
a() { timeout 40 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
mkdir -p $O
[ "$(lxc-info -P $P -n waydroid -sH)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1
top() { a dumpsys activity activities 2>/dev/null | grep -m1 topResumedActivity | grep -o '[a-zA-Z.]*/[a-zA-Z.]*'; }
hwc() { a pidof android.hardware.graphics.composer@2.1-service; }
mark=$(a date '+%m-%d %H:%M:%S.000')
since=$(date '+%Y-%m-%d %H:%M:%S')
echo "start: composer $(hwc) top $(top)"
a input tap 900 885
for i in 1 2 3; do sleep 10; echo "series t=$((i * 10)) s: composer $(hwc) top $(top)"; done
a screencap -p /data/local/tmp/hg-series.png; a cat /data/local/tmp/hg-series.png > $O/series.png
a input keyevent BACK
for i in 1 2 3 4; do sleep 10; echo "back t=$((i * 10)) s: composer $(hwc) top $(top)"; done
a screencap -p /data/local/tmp/hg-back.png; a cat /data/local/tmp/hg-back.png > $O/back.png
a logcat -d -v time -T "$mark" > $O/main.txt
a logcat -d -b crash -v time -T "$mark" > $O/crash.txt
echo "== composer lines"
grep -E 'wayland-hwc|E/hwcomposer|create_dmabuf_wl_buffer' $O/main.txt | cut -c1-200 | head -30
echo "== decoders: $(grep -c -E 'ByteVC[12]_dec.*created' $O/main.txt)"
echo "== SurfaceView lines"
grep -E 'SurfaceView' $O/main.txt | cut -c1-200 | head -8
echo "== crash buffer"
cut -c1-200 $O/crash.txt | head -10
echo "== KWin errors"
journalctl --since "$since" --no-pager -o short-precise | grep -E 'kwin.*(error|client communication)' | cut -c1-200 | head
