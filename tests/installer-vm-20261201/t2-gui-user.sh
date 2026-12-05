#!/bin/bash
# In the VM as root: (re)open the control center as the desktop user's own
# systemd user service, like a launch from the KDE menu (polkit then treats
# the request as coming from the user's active graphical session; a launch
# from an SSH session is "not authorized" without a prompt).
set -u
user=${1:-tester}
main=$(pgrep -u "$user" -o -f "/usr/lib/waydroid-desktop/electron/electron .*shell")
[ -n "$main" ] && kill "$main" && sleep 3 && echo "closed $main"
systemctl --user -M "$user@.host" stop waydroid-desktop-test.service 2>/dev/null
pid=$(pgrep -u "$user" -x plasmashell | head -1)
envs=()
while IFS= read -r line; do envs+=(--setenv="$line"); done < <(tr '\0' '\n' < /proc/$pid/environ |
    grep -E '^(DISPLAY|XAUTHORITY|XDG_SESSION_TYPE|XDG_CURRENT_DESKTOP|LANG)=')
systemd-run --user -M "$user@.host" --unit=waydroid-desktop-test "${envs[@]}" \
    /usr/bin/waydroid-desktop --software-ui
sleep 25
pgrep -u "$user" -af "electron .*shell" | head -1 | cut -c1-100
