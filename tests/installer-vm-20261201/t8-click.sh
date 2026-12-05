#!/bin/bash
# On the AOSC host as root: click the control center's 打开 Android 桌面 at
# (X, Y) while Android is frozen, then for 20 s record the waydroid
# processes, the container state and new waydroid.log lines in the VM.
# t8-click.sh X Y
set -u
cd "$(dirname "$0")"
before=$(bash vm.sh ssh 'wc -l < /var/lib/waydroid/waydroid.log')
CLICK_WAIT=0 bash click.sh "$1" "$2" t8-click-0.png >/dev/null 2>&1
for i in 1 2 3 4 5 6 7 8 9 10; do
    sleep 2
    echo "=== +$((i * 2)) s"
    bash vm.sh ssh 'lxc-info -P /var/lib/waydroid/lxc -n waydroid -s; ps -eo pid,etime,args | grep -E "[w]aydroid (show|app|session)|[p]kexec|[p]olkit-agent|[w]aydroid-desktop-helper" | cut -c1-110'
done
bash vm.sh screenshot t8-click-20.png >/dev/null 2>&1
echo "=== new waydroid.log lines"
bash vm.sh ssh "tail -n +$((before + 1)) /var/lib/waydroid/waydroid.log | grep -v -E 'getprop|^$' | head -30"
echo "=== bridge history"
bash vm.sh ssh 'journalctl --no-pager -n 30 _UID=1000 2>/dev/null | grep -i -E "waydroid|bridge|electron" | tail -15'
