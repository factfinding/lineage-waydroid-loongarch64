#!/bin/bash
# On the dev box: put a v0.3.0 zst pair (with its SHA256SUMS-zst) and a
# desktop deb into the Debian test VM over the guest SSH link: the pair into
# ~noctis/Downloads/waydroid (the pair there before moves to
# ~noctis/Downloads/waydroid-OLD), the deb into /root/NAME. Nothing is deleted.
# d8-put.sh RELEASE_DIR DEB OLD NAME
set -eu
release=$1 deb=$2 old=$3 name=$4
g() { sh "$HOME/aosp-la64/logs/debian-loong64-vm-20261017/guest-ssh" "$@"; }
dl=/home/noctis/Downloads
g "test ! -e $dl/waydroid-$old && mv $dl/waydroid $dl/waydroid-$old && install -d -o noctis -g noctis $dl/waydroid"
for f in SHA256SUMS-zst vendor.img.zst system.img.zst; do
    echo "$(date +%T) $f"
    g "cat > $dl/waydroid/$f" < "$release/$f"
done
g "chown noctis:noctis $dl/waydroid/* && cd $dl/waydroid && sha256sum -c SHA256SUMS-zst"
echo "$(date +%T) $name"
g "test ! -e /root/$name && cat > /root/$name" < "$deb"
g "sha256sum /root/$name"
sha256sum "$deb"
