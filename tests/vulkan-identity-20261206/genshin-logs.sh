#!/bin/bash
# On the device as root: keep the screen on (the user's standing maximum
# screen_off_timeout), then show the Genshin process's maps and the driver
# and game log lines.
P=/var/lib/waydroid/lxc
G=com.miHoYo.ys.bilibili
a() { timeout 30 lxc-attach -P $P -n waydroid --clear-env -v PATH=/system/bin:/system/xbin -- "$@"; }
[ "$(lxc-info -P $P -n waydroid -sH)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1
a settings put system screen_off_timeout 2147483647
echo "screen_off_timeout: $(a settings get system screen_off_timeout)"
a input keyevent KEYCODE_WAKEUP
sleep "${1:-0}"
[ "$(lxc-info -P $P -n waydroid -sH)" != FROZEN ] || waydroid container unfreeze > /dev/null 2>&1
pid=$(a pidof $G)
echo "pid: '$pid'"
[ -n "$pid" ] || exit 1
echo "== maps"
a sh -c "grep -o -E '[^ ]*(vulkan|VkLayer|libgallium|libGLES_mesa|libEGL_mesa)[^ ]*' /proc/$pid/maps | sort -u"
echo "== log"
a logcat -d -v time | grep -E "\( *$pid\)" |
    grep -E 'radv: |set vulkan allow|graphicsDeviceType|GraphicsDevice|AdjustPrimarySwapChain|Vulkan|GL_RENDERER|Renderer' |
    sed -E 's/^[0-9-]+ //' | head -24 | cut -c1-220
echo "crash buffer:"; a logcat -d -b crash -v time | tail -5 | cut -c1-200
