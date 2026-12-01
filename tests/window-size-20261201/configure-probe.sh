LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
P=persist.waydroid.window_size.com.android.calculator2
$LXC /system/bin/logcat -c
su - noctis -c "waydroid prop set $P 1280x720" >/dev/null 2>&1
su - noctis -c "env XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus waydroid app launch com.android.calculator2" >/dev/null 2>&1
sleep 8
$LXC /system/bin/dumpsys activity activities | grep -A40 "A=[0-9]*:com.android.calculator2" | grep -m1 -o "mBounds=Rect([^)]*)"
$LXC /system/bin/logcat -d | grep -i -E "hwcomposer|wayland|WaydroidHost|configure|calculator" | grep -i -E "size|configure|bound|scale|resize|geometry|[0-9]{3,4}x[0-9]{3,4}" | head -25
$LXC /system/bin/am force-stop com.android.calculator2
su - noctis -c "waydroid prop set $P \"\"" >/dev/null 2>&1
echo "restored [$($LXC /system/bin/getprop $P)]"
