#!/bin/bash
# On the AOSC host as root, with aosc-desktop-test shut off: start a new run
# from the clean baseline (snapshot clean-aosc-20261201). The base image is
# never written. The previous overlay and NVRAM are kept under the name given
# as $1 (e.g. interrupted-20261201); the new overlay is named by $2.
set -eu
V="virsh -c qemu:///system"
N=aosc-desktop-test
I=/data/libvirt/images
R=/data/libvirt/nvram
old=${1:?name for the previous run}
new=${2:?name for the new run}
[ "$($V domstate $N)" = "shut off" ]
current=$($V domblklist $N | awk '$1 == "vda" {print $2}')
echo "current overlay: $current"
qemu-img info "$current" | grep -E "^backing file:"
test ! -e "$I/$N.$old.qcow2"
test ! -e "$I/$N.$new.qcow2"
mv -n "$current" "$I/$N.$old.qcow2"
cp -a "$R/${N}_VARS.fd" "$R/$N-$old.fd"
qemu-img create -q -f qcow2 -b "$I/$N.qcow2" -F qcow2 "$I/$N.$new.qcow2"
chmod 600 "$I/$N.$new.qcow2"
cp "$R/$N-clean.fd" "$R/${N}_VARS.fd"
$V dumpxml --inactive $N > /root/$N-$new.xml
sed -i "s|<source file='$current'/>|<source file='$I/$N.$new.qcow2'/>|" /root/$N-$new.xml
grep -c "$N.$new.qcow2" /root/$N-$new.xml
$V define /root/$N-$new.xml > /dev/null
$V domblklist $N
qemu-img info --backing-chain "$I/$N.$new.qcow2" | grep -E "^image|^backing file"
sha256sum "$R/$N-clean.fd" "$R/${N}_VARS.fd" | cut -c1-16
