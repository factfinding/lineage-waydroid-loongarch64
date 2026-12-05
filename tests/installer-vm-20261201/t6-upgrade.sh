#!/bin/bash
# In the VM as root: upgrade waydroid-desktop from the package DEB ($1) with
# apt-get, as a user installing a new release would, then run the doctor in
# the desktop user's graphical session (its X11 or Wayland environment).
set -u
deb=$1 user=${2:-tester}
echo "before: $(dpkg-query -W -f '${Version}' waydroid-desktop)"
DEBIAN_FRONTEND=noninteractive apt-get install -y "$deb" > /root/apt-upgrade.log 2>&1
echo "apt-get exit $?"
grep -E "^(Setting up|Unpacking|E:|Err)" /root/apt-upgrade.log | cut -c1-100 | head
echo "after: $(dpkg-query -W -f '${Version}' waydroid-desktop)"
grep -c -- '--idle-time=0' /usr/lib/waydroid-desktop/waydroid_desktop/runtime.py 2>/dev/null ||
    grep -rl -- '--idle-time=0' /usr/lib/waydroid-desktop | head -2
pid=$(pgrep -u "$user" -x plasmashell | head -1)
envs=$(tr '\0' '\n' < /proc/$pid/environ |
    grep -E '^(DISPLAY|WAYLAND_DISPLAY|XAUTHORITY|XDG_RUNTIME_DIR|XDG_SESSION_TYPE)=' | tr '\n' ' ')
echo "session: $envs"
su - "$user" -c "env $envs waydroid-desktop doctor" 2>/dev/null | python3 -c '
import json, sys
for check in json.load(sys.stdin)["checks"]:
    if check["id"] in ("graphics", "runtime", "pages"):
        print("  %-5s %-9s %s" % (check["state"], check["id"], check["detail"]))'
