#!/bin/bash
# On the AOSC host as root, with debian-loong64-test shut off: start a new run
# from the 4 KiB baseline (snapshot debian-4k-binder-20261018: GXDE 6.10.4 4k
# kernel, Binder; no installer, images or AOSC kernel). Its frozen overlay
# debian-loong64-test.1792246573 is never written. The current overlay stays
# where it is; the domain gets a new overlay named by $1 and the baseline's
# NVRAM, after the current NVRAM is kept as <name>-before-$1.fd.
set -eu
V="virsh -c qemu:///system"
N=debian-loong64-test
I=/data/libvirt/images
R=/data/libvirt/nvram
new=${1:?name for the new run}
base=$I/$N.1792246573
[ "$($V domstate $N)" = "shut off" ]
current=$($V domblklist $N | awk '$1 == "vda" {print $2}')
echo "current overlay: $current (kept)"
test ! -e "$I/$N.$new.qcow2"
test ! -e "$R/$N-before-$new.fd"
cp -a "$R/${N}_VARS.fd" "$R/$N-before-$new.fd"
qemu-img create -q -f qcow2 -b "$base" -F qcow2 "$I/$N.$new.qcow2"
chmod 600 "$I/$N.$new.qcow2"
cp "$R/$N-4k-20261018.fd" "$R/${N}_VARS.fd"
$V dumpxml --inactive $N > /root/$N-$new.xml
sed -i "s|<source file='$current'/>|<source file='$I/$N.$new.qcow2'/>|" /root/$N-$new.xml
grep -c "$N.$new.qcow2" /root/$N-$new.xml
$V define /root/$N-$new.xml > /dev/null
$V domblklist $N
qemu-img info --backing-chain "$I/$N.$new.qcow2" | grep -E "^image|^backing file:"
