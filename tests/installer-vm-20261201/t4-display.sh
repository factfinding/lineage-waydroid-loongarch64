#!/bin/bash
# In the VM as root: why the Android session shows no window. Prints the
# graphics properties, hwcomposer/gralloc log lines, the SurfaceFlinger
# layers and the desktop session log. $1 is the desktop user (default tester).
set -u
user=${1:-tester}
sh() { waydroid shell "$@" 2>/dev/null | tr -d '\r'; }
for p in persist.waydroid.multi_windows ro.hardware.gralloc ro.hardware.egl \
    ro.hardware.vulkan debug.renderengine.backend ro.hardware.hwcomposer \
    waydroid.host_gpu persist.waydroid.fake_touch waydroid.display_scale \
    waydroid.active_apps persist.waydroid.width persist.waydroid.height; do
    echo "$p=$(sh getprop $p)"
done
echo "--- waydroid_base.prop graphics lines"
grep -E 'gralloc|egl|vulkan|renderengine|hwcomposer|multi_windows' /var/lib/waydroid/waydroid_base.prop
echo "--- waydroid.cfg"
sed -n '1,40p' /var/lib/waydroid/waydroid.cfg
echo "--- hwcomposer / gralloc / wayland log"
sh logcat -d | grep -iE 'hwcomposer|hwc|gralloc|dmabuf|dma-buf|wayland|wl_|minigbm|gbm' | head -60
echo "--- SurfaceFlinger layers"
sh dumpsys SurfaceFlinger --list | head -30
echo "--- displays"
sh dumpsys SurfaceFlinger --display-id
echo "--- session log"
tail -40 /home/$user/.local/state/waydroid-desktop/session.log 2>/dev/null
echo "--- weston processes"
ps -eo pid,user,etime,args | grep -E '[w]eston|[w]aydroid' | cut -c1-200
