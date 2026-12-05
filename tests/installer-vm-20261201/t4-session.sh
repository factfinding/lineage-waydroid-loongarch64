#!/bin/bash
# In the VM as root: start Android as the control center does (its
# runtime.Session, in the desktop user's graphical session: native Wayland,
# or nested Weston on X11), wait for boot, then open Settings as an app
# window. $1 is the desktop user (default tester).
set -u
user=${1:-tester}
pid=$(pgrep -u "$user" -x plasmashell | head -1)
[ -n "$pid" ] || { echo "no plasmashell for $user" >&2; exit 1; }
envs=$(tr '\0' '\n' < /proc/$pid/environ |
    grep -E '^(DISPLAY|WAYLAND_DISPLAY|XAUTHORITY|XDG_RUNTIME_DIR|DBUS_SESSION_BUS_ADDRESS|XDG_SESSION_TYPE)=' |
    tr '\n' ' ')
echo "session: $envs"
cat > /tmp/t4-start.py <<'EOF'
import sys
import time
sys.path.insert(0, "/usr/lib/waydroid-desktop")
from waydroid_desktop import runtime
session = runtime.Session()
start = time.time()
session.start()
print("session running after %.0f s, display %s" % (time.time() - start, session.env.get("WAYLAND_DISPLAY")))
EOF
chmod 644 /tmp/t4-start.py
su - "$user" -c "env $envs python3 -I /tmp/t4-start.py" 2>&1 | tail -5
start=$(date +%s)
for i in $(seq 1 90); do
    [ "$(waydroid shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = 1 ] && break
    sleep 10
done
echo "boot_completed=$(waydroid shell getprop sys.boot_completed 2>/dev/null | tr -d '\r') after $(( $(date +%s) - start )) s more"
echo "incremental $(waydroid shell getprop ro.build.version.incremental 2>/dev/null | tr -d '\r'), berberis props $(waydroid shell getprop 2>/dev/null | grep -c '^\[berberis\.')"
cat > /tmp/t4-open.py <<'EOF'
import sys
sys.path.insert(0, "/usr/lib/waydroid-desktop")
from waydroid_desktop import runtime
session = runtime.Session()
session.ensure_display()
session.launch("com.android.settings")
print("launched")
EOF
chmod 644 /tmp/t4-open.py
su - "$user" -c "env $envs python3 -I /tmp/t4-open.py" 2>&1 | tail -3
sleep 20
waydroid shell dumpsys activity activities 2>/dev/null | grep -E "topResumedActivity" | head -1
echo "--- crash buffer"
waydroid shell logcat -b crash -d 2>/dev/null | head -10
echo "--- session log"
tail -5 /home/$user/.local/state/waydroid-desktop/session.log 2>/dev/null
waydroid status 2>&1 | head -3
