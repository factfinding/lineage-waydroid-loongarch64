LXC="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
P=persist.waydroid.window_size.com.android.calculator2
ENV="XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus"
cat > /tmp/wsgeo.js <<"JS"
for (const w of workspace.windowList()) {
  const id = String(w.resourceClass) + "|" + String(w.resourceName) + "|" + String(w.desktopFileName);
  if (id.indexOf("waydroid") < 0) continue;
  const r = (g) => g ? `${g.x},${g.y} ${g.width}x${g.height}` : "-";
  print(`wsgeo ${id} caption=${w.caption} frame=${r(w.frameGeometry)} client=${r(w.clientGeometry)} buffer=${r(w.bufferGeometry)} noBorder=${w.noBorder}`);
}
JS
chmod 644 /tmp/wsgeo.js
su - noctis -c "waydroid prop set $P 1280x720" >/dev/null 2>&1
su - noctis -c "env $ENV waydroid app launch com.android.calculator2" >/dev/null 2>&1
sleep 8
$LXC /system/bin/dumpsys activity activities | grep -A40 "A=[0-9]*:com.android.calculator2" | grep -m1 -o "mBounds=Rect([^)]*)"
su - noctis -c "env $ENV qdbus org.kde.KWin /Scripting org.kde.kwin.Scripting.loadScript /tmp/wsgeo.js wsgeo; env $ENV qdbus org.kde.KWin /Scripting org.kde.kwin.Scripting.start" >/dev/null 2>&1
sleep 2
su - noctis -c "env $ENV qdbus org.kde.KWin /Scripting org.kde.kwin.Scripting.unloadScript wsgeo" >/dev/null 2>&1
su - noctis -c "journalctl --user -b --since -1min --no-pager" | grep wsgeo | tail -5
$LXC /system/bin/am force-stop com.android.calculator2
su - noctis -c "waydroid prop set $P \"\"" >/dev/null 2>&1
echo "restored [$($LXC /system/bin/getprop $P)]"
rm -f /tmp/wsgeo.js
