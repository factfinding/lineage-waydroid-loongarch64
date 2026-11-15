#!/bin/bash
# Root part of the tab-mode check with the fixed hwcomposer.
OUT=/home/noctis/tabs-exp3
LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
sleep 45
p1=$(timeout 10 $LXC /system/bin/pidof android.hardware.graphics.composer@2.1-service)
D=$(cat $OUT/dir)
sudo -u noctis python3 /home/noctis/rfb-check.py $D/video.sock
sleep 20
p2=$(timeout 10 $LXC /system/bin/pidof android.hardware.graphics.composer@2.1-service)
echo "composer pid $p1 -> $p2"
echo "import failures: $(grep -c 'Failed to import DMA-BUF' $OUT/sway.log)"
echo "fatal dmabuf errors: $(grep -c 'importing the supplied dmabufs failed' $OUT/sway.log)"
echo "client disconnects: $(grep -c 'error in client communication' $OUT/sway.log)"
timeout 20 $LXC /system/bin/logcat -d | grep -E "not a dma-buf|failed to create a wayland buffer" | tail -3
chown -R noctis: $OUT
