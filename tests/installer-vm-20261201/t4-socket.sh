#!/bin/bash
# In the VM as root: the nested Weston socket of the desktop user after a
# Weston crash, whether anything still listens on it, the full crash buffer
# and the coredump record.
set -u
user=${1:-tester}
run=/run/user/$(id -u "$user")
ls -la $run | grep -E 'wayland|waydroid' 
python3 - "$run/waydroid-desktop-0" <<'PY'
import socket, sys
s = socket.socket(socket.AF_UNIX)
try:
    s.connect(sys.argv[1]); print("connect: ok")
except OSError as e:
    print("connect:", e)
PY
echo "--- crash buffer, process lines"
timeout 60 waydroid shell -- logcat -b crash -d 2>&1 | tr -d '\r' | grep -E 'FATAL|Process:|signal|Fatal|>>>' | head
echo "--- coredump"
coredumpctl list --no-pager 2>/dev/null | tail -3
weston --version 2>&1
