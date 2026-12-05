#!/bin/bash
# In the VM as root: upgrade waydroid-desktop from DEB ($1), then restart the
# running control center (its Electron main process, by PID, keeping
# --software-ui) in the desktop user's graphical session so the new code
# runs. The Android session is a separate process group and keeps running.
set -u
deb=$1 user=${2:-tester}
pattern='^/usr/lib/waydroid-desktop/electron/electron (--software-ui )?/usr/lib/waydroid-desktop/shell$'
echo "before: $(dpkg-query -W -f '${Version}' waydroid-desktop) $(sha256sum < /usr/lib/waydroid-desktop/waydroid_desktop/bridge.py | cut -c1-12)"
DEBIAN_FRONTEND=noninteractive apt-get install -y --reinstall "$deb" > /root/apt-upgrade.log 2>&1
echo "apt-get exit $?"
echo "after: $(dpkg-query -W -f '${Version}' waydroid-desktop) $(sha256sum < /usr/lib/waydroid-desktop/waydroid_desktop/bridge.py | cut -c1-12)"
main=$(pgrep -u "$user" -f "$pattern" | head -1)
flags=""
if [ -n "$main" ]; then
    tr '\0' ' ' < /proc/$main/cmdline | grep -q -- --software-ui && flags=--software-ui
    echo "old control center: $main $flags"
    kill "$main"
    for _ in $(seq 20); do kill -0 "$main" 2>/dev/null || break; sleep 0.5; done
    kill -0 "$main" 2>/dev/null && echo "still running" && exit 1
fi
pid=$(pgrep -u "$user" -x plasmashell | head -1)
envs=$(tr '\0' '\n' < /proc/$pid/environ |
    grep -E '^(DISPLAY|WAYLAND_DISPLAY|XAUTHORITY|XDG_RUNTIME_DIR|XDG_SESSION_TYPE|DBUS_SESSION_BUS_ADDRESS)=' | tr '\n' ' ')
su - "$user" -c "env $envs TERM=dumb setsid waydroid-desktop $flags > /dev/null 2>&1 < /dev/null &"
sleep 10
echo "new control center: $(pgrep -u "$user" -f "$pattern" | head -1)"
ps -eo pid,etime,args | grep -E "[w]aydroid (show|session|app)|[w]aydroid-desktop-bridge" | cut -c1-80
lxc-info -P /var/lib/waydroid/lxc -n waydroid -s
