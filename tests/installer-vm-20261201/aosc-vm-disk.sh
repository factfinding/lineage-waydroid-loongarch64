#!/bin/bash
# Stage 1 of the clean AOSC OS desktop test VM (aosc-desktop-test): an 80 GiB
# qcow2 with a GPT (512 MiB EFI system partition, ext4 root), filled from the
# official desktop tarball (checked against the manifest SHA-256), as an AOSC
# installation on a Loongson machine has it. Leaves the root mounted at
# $D/mnt (ESP at $D/mnt/efi) on /dev/nbd0 for stage 2. Refuses to touch an
# existing image, domain or busy nbd device. Runs on the AOSC host as root.
set -euo pipefail
D=/data/libvirt/install/aosc-desktop-test
TAR=$D/aosc-os_desktop_20261017_loongarch64.tar.xz
IMG=/data/libvirt/images/aosc-desktop-test.qcow2
NBD=/dev/nbd0
MNT=$D/mnt
grep -q "aosc-os_desktop_20261017_loongarch64.tar.xz: OK" $D/download.log || { echo "tarball not verified"; exit 1; }
virsh -c qemu:///system dominfo aosc-desktop-test >/dev/null 2>&1 && { echo "domain exists"; exit 1; }
[ -e $IMG ] && { echo "$IMG exists"; exit 1; }
modprobe nbd max_part=8
[ "$(cat /sys/block/nbd0/size)" = 0 ] || { echo "$NBD busy"; exit 1; }
qemu-img create -q -f qcow2 $IMG 80G
qemu-nbd --connect=$NBD $IMG
# The device has no size until qemu-nbd finishes the handshake.
for i in $(seq 1 50); do [ "$(cat /sys/block/nbd0/size)" != 0 ] && break; sleep 0.2; done
[ "$(cat /sys/block/nbd0/size)" != 0 ] || { echo "$NBD has no size"; qemu-nbd --disconnect $NBD; exit 1; }
udevadm settle
sgdisk -Z $NBD >/dev/null
sgdisk -n1:1MiB:+512MiB -t1:ef00 -c1:EFI -n2:0:0 -t2:8300 -c2:aosc-root $NBD >/dev/null
partprobe $NBD
sleep 2
mkfs.vfat -F32 -n EFI ${NBD}p1 >/dev/null
mkfs.ext4 -q -L aosc-root ${NBD}p2
mkdir -p $MNT
mount ${NBD}p2 $MNT
mkdir -p $MNT/efi
mount ${NBD}p1 $MNT/efi
echo "extracting $(date +%T)"
xz -T0 -dc $TAR | tar -x -p --xattrs --xattrs-include='*' --numeric-owner -C $MNT
echo "extracted $(date +%T)"
df -h $MNT | tail -1
ls -la $MNT/boot $MNT/efi
ls $MNT/usr/lib/modules
grep -h -v "^#" $MNT/etc/fstab 2>/dev/null | head
