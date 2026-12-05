#!/bin/bash
# In the Debian test VM as root (test VM only): copy the 0.9.2 deb and the
# v0.3.0 release files from the read-only disk that the host attached (label
# vmshare; the libvirt firewall rejects guest connections to the host) into
# the Downloads folder of noctis, check them, install the deb with apt, and
# turn on a temporary SDDM autologin into Plasma (Wayland) for noctis, so
# that no password is typed at the greeter.
# Undo: rm /etc/sddm.conf.d/zz-test-autologin.conf
# d1-prepare.sh DEB_SHA256
set -u
deb_sha=$1
src=/mnt/vmshare
dir=/home/noctis/Downloads/waydroid
deb=/root/waydroid-desktop_0.9.2_loong64.deb
mkdir -p $src
mountpoint -q $src || mount -o ro LABEL=vmshare $src || exit 1
install -d -o noctis -g noctis /home/noctis/Downloads "$dir"
for f in SHA256SUMS-zst vendor.img.zst system.img.zst; do
    cp "$src/$f" "$dir/$f" || { echo "copy $f failed"; exit 1; }
done
chown noctis:noctis "$dir"/*
(cd "$dir" && sha256sum -c SHA256SUMS-zst) || exit 1
cp "$src/$(basename $deb)" "$deb" || { echo "copy deb failed"; exit 1; }
umount $src
echo "$deb_sha  $deb" | sha256sum -c || exit 1
apt-get update -q > /root/apt-update.log 2>&1; echo "apt-get update exit $?"
DEBIAN_FRONTEND=noninteractive apt-get install -y "$deb" > /root/apt-install.log 2>&1
echo "apt-get install exit $?"
tail -3 /root/apt-install.log
dpkg-query -W -f '${Package} ${Version}\n' waydroid-desktop
mkdir -p /etc/sddm.conf.d
printf '[Autologin]\nUser=noctis\nSession=plasma\n' > /etc/sddm.conf.d/zz-test-autologin.conf
systemctl restart sddm
for _ in $(seq 30); do
    s=$(loginctl list-sessions --no-legend | awk '$3 == "noctis" && $4 == "seat0" {print $1}')
    [ -n "$s" ] && break
    sleep 2
done
sleep 10
loginctl show-session "$s" -p Type -p State -p Active -p Desktop
pgrep -a -u noctis -x plasmashell; pgrep -a -u noctis kwin_wayland | head -1
