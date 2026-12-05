#!/bin/bash
# In the Debian test VM as root: a new install on top of a provisioned one,
# without deleting anything. Stops the control center, Android and the
# container; moves the Waydroid configuration, the Android data and the
# desktop receipt aside (suffix SUFFIX, default provisioned-20261205;
# refused if present);
# reinstalls the desktop package DEB (checked against SHA256) and runs its
# helper install with the downloaded images and LOCALE, as the control
# center would through pkexec; prints the first-boot properties.
# With IMAGES=1 the installed image pair (/etc/waydroid-extra/images) is
# moved aside too, so the helper imports the downloaded one.
# d3-fresh.sh DEB SHA256 LOCALE [SUFFIX]
set -eu
deb=$1 sum=$2 locale=$3 user=noctis
suffix=${4:-provisioned-20261205}
home=$(getent passwd "$user" | cut -d: -f6)
moves="/var/lib/waydroid $home/.local/share/waydroid /var/lib/waydroid-desktop/receipt.json"
[ "${IMAGES:-0}" = 1 ] && moves="$moves /etc/waydroid-extra/images"
for path in $moves; do
    [ -e "$path" ] || { echo "missing $path"; exit 1; }
    [ ! -e "$path.$suffix" ] || { echo "$path.$suffix exists"; exit 1; }
done
echo "$sum  $deb" | sha256sum -c -
pattern='^/usr/lib/waydroid-desktop/electron/electron (--software-ui )?/usr/lib/waydroid-desktop/shell$'
main=$(pgrep -u "$user" -f "$pattern" | head -1 || true)
if [ -n "$main" ]; then
    echo "stopping control center $main"
    kill "$main"
    for _ in $(seq 20); do kill -0 "$main" 2>/dev/null || break; sleep 0.5; done
fi
uid=$(id -u "$user")
runuser -u "$user" -- env XDG_RUNTIME_DIR=/run/user/$uid \
    DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$uid/bus waydroid session stop || true
for _ in $(seq 30); do
    [ "$(lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH 2>/dev/null)" != RUNNING ] &&
        [ "$(lxc-info -P /var/lib/waydroid/lxc -n waydroid -sH 2>/dev/null)" != FROZEN ] && break
    sleep 1
done
systemctl stop waydroid-container.service
waydroid status | head -2
if findmnt -rn -o TARGET | grep waydroid; then echo "Waydroid mounts left"; exit 1; fi
apt-get install -y --reinstall "$deb" 2>&1 | tail -3
for path in $moves; do mv -v "$path" "$path.$suffix"; done
/usr/libexec/waydroid-desktop-helper install --software --images "$home/Downloads/waydroid" --locale "$locale"
echo "== waydroid.cfg [properties]"
sed -n '/^\[properties\]/,/^\[/p' /var/lib/waydroid/waydroid.cfg
echo "== waydroid_base.prop"
grep -E 'setupwizard|locale|timezone|gralloc|egl' /var/lib/waydroid/waydroid_base.prop
systemctl is-active waydroid-container.service
