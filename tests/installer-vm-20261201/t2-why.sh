#!/bin/bash
# In the VM as root: why the control center's pkexec install failed.
user=${1:-tester}
echo "--- journal (polkit/pkexec, last 10 min)"
journalctl --since "-10 min" --no-pager -o short-iso 2>/dev/null | grep -iE "pkexec|polkit|waydroid-desktop" | cut -c1-220 | tail -20
echo "--- state files"
ls -la /home/$user/.local/state/waydroid-desktop/ 2>&1
for f in /home/$user/.local/state/waydroid-desktop/*.log; do echo "== $f"; tail -15 "$f" | cut -c1-220; done
echo "--- polkit action"
ls /usr/share/polkit-1/actions/ | grep -i waydroid
grep -A3 -E "<defaults>" /usr/share/polkit-1/actions/*waydroid* 2>/dev/null | head -8
id $user
