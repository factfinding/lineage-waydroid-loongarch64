#!/bin/sh
# Read-only: Geekbench's installed files, extracted libs and recent broker/app log lines.
H=/home/noctis/.local/share/waydroid/data
A="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
$A /system/bin/sh -c '
p=$(pm path com.primatelabs.parkdale); echo "$p"
d=$(dirname $(echo "$p" | head -1 | cut -d: -f2))
ls -la $d; ls -laR $d/lib 2>/dev/null | head -20
dumpsys package com.primatelabs.parkdale | grep -i -e primaryCpuAbi -e "flags=" -e legacyNativeLibraryDir -e "extractNativeLibs" | head
'
for f in $(find $H/app -maxdepth 3 -path "*parkdale*" -name "*.apk"); do
  echo "== $f"; unzip -lv "$f" 2>/dev/null | grep -i "\.so$" | awk '{print $1, $2, $8}' | sort -n | tail -8
done
echo "== app private dirs"
ls -la $H/data/com.primatelabs.parkdale/ 2>/dev/null
find $H/data/com.primatelabs.parkdale -name "*.so" -size +1M -exec ls -la {} \; 2>/dev/null | head
echo "== logcat (berberis-aot / profile / parkdale)"
$A /system/bin/logcat -d -v threadtime -b main,system 2>/dev/null | grep -i -e "berberis.*aot" -e "berberis.*profile" | tail -25
$A /system/bin/logcat -d -v threadtime -b all 2>/dev/null | grep -i "parkdale" | grep -i -e "start proc" -e "died" -e "kill" -e "Process " | tail -10
