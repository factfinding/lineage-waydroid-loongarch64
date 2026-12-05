#!/bin/bash
# In the VM as root: make the desktop user's nested Weston die as it did
# after its idle sleep (SIGSEGV), and show what is left: the session, the
# container, the socket file.
set -u
user=${1:-tester}
pid=$(pgrep -u "$user" -x weston | head -1)
[ -n "$pid" ] || { echo "no weston for $user"; exit 1; }
tr '\0' ' ' < /proc/$pid/cmdline; echo
grep -c "entering sleep mode" /home/$user/.local/state/waydroid-desktop/session.log | sed 's/^/sleep lines in session.log: /'
kill -SEGV "$pid"
sleep 3
echo "weston $pid: $(ps -o stat= -p "$pid" 2>/dev/null || echo gone)"
ls -la /run/user/$(id -u "$user")/ | grep waydroid-desktop
waydroid status 2>&1 | grep -E 'Session|Container|Wayland'
