#!/bin/bash
# In the VM as root: restart the control center the way a Plasma 6 menu
# launch runs it, in a transient systemd user scope (app.slice). Launched
# from root's SSH session through su, it belonged to that remote session,
# so polkit (allow_active) refused its status helper ("授权已取消或被拒绝").
# Stops the old Electron main process by PID. t11-relaunch.sh [USER [UI]]:
# UI defaults to --software-ui (no GPU); pass "" for a plain menu launch.
set -u
user=${1:-tester}
ui=${2---software-ui}
pattern='^/usr/lib/waydroid-desktop/electron/electron (--software-ui )?/usr/lib/waydroid-desktop/shell$'
main=$(pgrep -u "$user" -f "$pattern" | head -1)
if [ -n "$main" ]; then
    echo "old control center: $main ($(cut -d: -f3 /proc/$main/cgroup | head -1))"
    kill "$main"
    for _ in $(seq 20); do kill -0 "$main" 2>/dev/null || break; sleep 0.5; done
    kill -0 "$main" 2>/dev/null && echo "still running" && exit 1
fi
pid=$(pgrep -u "$user" -x plasmashell | head -1)
envs=$(tr '\0' '\n' < /proc/$pid/environ |
    grep -E '^(DISPLAY|WAYLAND_DISPLAY|XAUTHORITY|XDG_RUNTIME_DIR|XDG_SESSION_TYPE|XDG_CURRENT_DESKTOP|DBUS_SESSION_BUS_ADDRESS)=' | tr '\n' ' ')
su - "$user" -c "env $envs TERM=dumb setsid -f systemd-run --user --scope --quiet --unit=app-waydroid-desktop-t11-\$\$ waydroid-desktop $ui > /dev/null 2>&1 < /dev/null"
sleep 10
main=$(pgrep -u "$user" -f "$pattern" | head -1)
echo "new control center: $main ($(cut -d: -f3 /proc/$main/cgroup 2>/dev/null | head -1))"
waydroid status | head -2
