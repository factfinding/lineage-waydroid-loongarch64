#!/bin/bash
# Stage 2 of the clean AOSC OS desktop test VM: configures the root that
# stage 1 left mounted at $D/mnt (/dev/nbd0) the way an installation would
# have it, then unmounts and disconnects it.
#   - fstab by UUID (root ext4, ESP on /efi like the host), hostname;
#   - user "tester" in wheel/audio/video/input/render/kvm with a random
#     password, kept only in $D/credentials.txt (root, 0600);
#   - a dedicated SSH key ($D/id_ed25519, root-only) for root and tester;
#   - plasmalogin autologin of tester to Plasma (X11): the tarball has no
#     Wayland session package (plasma-workspace-wayland-session);
#   - dracut initramfs for both kernels (16k, 4k), GRUB on the removable EFI
#     path without NVRAM entries, menu generated as AOSC does (16k first).
# Machine ID and SSH host keys are generated at first boot (empty
# /etc/machine-id, sshdgenkeys.service). Runs on the AOSC host as root.
set -euo pipefail
D=/data/libvirt/install/aosc-desktop-test
MNT=$D/mnt
NBD=/dev/nbd0
findmnt $MNT >/dev/null && findmnt $MNT/efi >/dev/null || { echo "root not mounted"; exit 1; }
[ -e $D/credentials.txt ] && { echo "already configured"; exit 1; }
ROOT_UUID=$(blkid -s UUID -o value ${NBD}p2)
ESP_UUID=$(blkid -s UUID -o value ${NBD}p1)
cat > $MNT/etc/fstab <<EOF
UUID=$ROOT_UUID / ext4 defaults 0 1
UUID=$ESP_UUID /efi vfat defaults,nofail 0 0
EOF
echo aosc-desktop-test > $MNT/etc/hostname
for m in dev dev/pts proc sys run; do mount --bind /$m $MNT/$m; done
cleanup() {
    for m in run sys proc dev/pts dev; do umount $MNT/$m 2>/dev/null || true; done
}
trap cleanup EXIT

# The tarball has no /etc/machine-id at all (not an empty one): without it
# systemd-userwork fails every lookup with ENOENT, pam_systemd registers no
# session and plasmalogin autologin fails ("Failed to create xauth file").
# The AOSC installer creates it and sets the locale; so does this script.
chroot $MNT systemd-machine-id-setup
echo LANG=zh_CN.UTF-8 > $MNT/etc/locale.conf
chroot $MNT useradd -m -G wheel,audio,video,input,render,kvm -s /bin/bash tester
PASSWORD=$(head -c 12 /dev/urandom | base64 | tr -d '/+=')
echo "tester:$PASSWORD" | chroot $MNT chpasswd
umask 077
printf 'VM aosc-desktop-test (clean AOSC OS desktop 20261017)\nuser tester\npassword %s\n' "$PASSWORD" > $D/credentials.txt
[ -e $D/id_ed25519 ] || ssh-keygen -q -t ed25519 -N "" -C aosc-desktop-test -f $D/id_ed25519
for home in root home/tester; do
    mkdir -p $MNT/$home/.ssh
    cp $D/id_ed25519.pub $MNT/$home/.ssh/authorized_keys
    chmod 700 $MNT/$home/.ssh
    chmod 600 $MNT/$home/.ssh/authorized_keys
done
chroot $MNT chown -R tester:tester /home/tester/.ssh
umask 022

sed -i -e 's/^User=$/User=tester/' -e 's/^Session=$/Session=plasmax11/' $MNT/etc/plasmalogin.conf
grep -A8 '^\[Autologin\]' $MNT/etc/plasmalogin.conf | grep -E '^(User|Session)='

for kernel in $(ls $MNT/usr/lib/modules); do
    chroot $MNT dracut --force --quiet --no-hostonly --kver $kernel /boot/initramfs-$kernel.img
done
ls -la $MNT/boot
chroot $MNT grub-install --target=loongarch64-efi --efi-directory=/efi --removable --no-nvram
chroot $MNT grub-mkconfig -o /boot/grub/grub.cfg 2>&1 | tail -4
grep -E "^menuentry|^submenu|root=UUID" $MNT/boot/grub/grub.cfg | cut -c1-120 | head -8
find $MNT/efi -type f | head
cleanup
trap - EXIT
sync
umount $MNT/efi
umount $MNT
qemu-nbd --disconnect $NBD
echo "stage 2 done"
