#!/bin/bash
# In the VM as root: open the control center as the desktop user ($1, default
# tester) in its graphical session, or close it again with "$2" = stop.
set -u
user=${1:-tester}
if [ "${2:-}" = stop ]; then
    for p in $(pgrep -u "$user" -f "/usr/lib/waydroid-desktop/electron/electron /usr/lib/waydroid-desktop/shell"); do
        ps -o pid=,ppid=,args= -p "$p" | cut -c1-120
    done
    main=$(pgrep -u "$user" -o -f "/usr/lib/waydroid-desktop/electron/electron /usr/lib/waydroid-desktop/shell")
    [ -n "$main" ] && kill "$main" && echo "closed $main"
    exit 0
fi
pid=$(pgrep -u "$user" -x plasmashell | head -1)
envs=$(tr '\0' '\n' < /proc/$pid/environ |
    grep -E '^(DISPLAY|WAYLAND_DISPLAY|XAUTHORITY|XDG_RUNTIME_DIR|DBUS_SESSION_BUS_ADDRESS|XDG_SESSION_TYPE)=' |
    tr '\n' ' ')
su - "$user" -c "env $envs setsid -f waydroid-desktop --software-ui > /tmp/gui-$user.log 2>&1 < /dev/null"
sleep 20
pgrep -u "$user" -af electron | cut -c1-100 | head -3
tail -3 /tmp/gui-$user.log
