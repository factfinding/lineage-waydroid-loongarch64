#!/bin/bash
# On the dev box: copy the AOSC host's 7.1.13-aosc-main-4k kernel and modules
# into the Debian test VM (as on 2026-10-18; the 4k-binder baseline's GXDE
# 6.10.4 kernel lacks newfstatat/fstat), let Debian build the initramfs and
# make it the GRUB default. Reboot the VM afterwards. The archive is fetched
# whole and checked before it is unpacked in the guest.
set -eu
K=7.1.13-aosc-main-4k
here=$(cd "$(dirname "$0")" && pwd)
G=$here/../../../logs/debian-loong64-vm-20261017/guest-ssh
T=$here/../../../logs/release-v0.3.0/kernel-$K.tar
ssh la64-root "tar -C / -cf - boot/vmlinuz-$K usr/lib/modules/$K" > "$T.part"
mv "$T.part" "$T"
sum=$(sha256sum "$T" | cut -c1-64)
echo "archive $(stat -c %s "$T") bytes, $(tar -tf "$T" | wc -l) entries"
"$G" "cat > /root/kernel-$K.tar" < "$T"
"$G" "set -e
echo '$sum  /root/kernel-$K.tar' | sha256sum -c
rm -rf /usr/lib/modules/$K
tar -C / -xf /root/kernel-$K.tar
find /usr/lib/modules/$K -type f | wc -l
depmod $K
update-initramfs -c -k $K 2>&1 | tail -2
mkdir -p /root/waydroid-desktop-kernel-test
f=/etc/default/grub.d/91-installer-test-kernel.cfg
if [ -e \$f ]; then cp -n \$f /root/waydroid-desktop-kernel-test/91-installer-test-kernel.cfg.baseline; fi
printf '%s\n' 'GRUB_DEFAULT=\"Advanced options for Debian GNU/Linux>Debian GNU/Linux, with Linux $K\"' > \$f
update-grub 2>&1 | grep -E 'Found linux|done' | head
grep -c \"$K\" /boot/grub/grub.cfg"
