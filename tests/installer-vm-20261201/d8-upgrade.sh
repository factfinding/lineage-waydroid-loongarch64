#!/bin/bash
# On the dev box: upgrades the Debian test VM in place to a rebuilt desktop
# deb (same version, dpkg -i), restarts the control center as noctis the way
# a menu launch runs it (t11-relaunch.sh) and, with RESET_SWITCHES=1, clears
# the window and cursor switch properties back to unset, as on a new install.
# d8-upgrade.sh DEB NAME
set -eu
deb=$1 name=$2
g() { sh "$HOME/aosp-la64/logs/debian-loong64-vm-20261017/guest-ssh" "$@"; }
a() { g "timeout -s KILL 30 lxc-attach -P /var/lib/waydroid/lxc -n waydroid --clear-env -- /system/bin/sh -c '$*'" 2>/dev/null | tr -d '\r'; }
here=$(dirname "$0")
g "cat > /root/$name" < "$deb"
echo "$(sha256sum < "$deb" | cut -d" " -f1)  /root/$name" | g 'sha256sum -c'
g "dpkg -i /root/$name 2>&1 | tail -3"
g 'cat > /root/t11-relaunch.sh' < "$here/t11-relaunch.sh"
g 'bash /root/t11-relaunch.sh noctis ""' | tr -d '\r'
if [ "${RESET_SWITCHES:-0}" = 1 ]; then
    a 'setprop persist.waydroid.multi_windows ""; setprop persist.waydroid.cursor_on_subsurface ""'
fi
a 'echo multi_windows=[$(getprop persist.waydroid.multi_windows)] cursor=[$(getprop persist.waydroid.cursor_on_subsurface)] host_tz=[$(getprop persist.waydroid.host_timezone)] tz=$(getprop persist.sys.timezone)'
