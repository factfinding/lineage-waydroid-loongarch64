#!/bin/bash
# Stage 3 of the clean AOSC OS desktop test VM: defines aosc-desktop-test from
# the Debian test VM's domain (same machine, firmware, CPU and devices) with
# its own disk, NVRAM (from the firmware template) and MAC, boots it, waits
# for its DHCP lease and SSH, and reports kernel, page size and the graphical
# session. Runs on the AOSC host as root.
set -euo pipefail
D=/data/libvirt/install/aosc-desktop-test
NAME=aosc-desktop-test
MAC=52:54:00:64:00:15
V="virsh -c qemu:///system"
$V dominfo $NAME >/dev/null 2>&1 && { echo "domain exists"; exit 1; }
[ -e $D/credentials.txt ] && [ "$(cat /sys/block/nbd0/size)" = 0 ] || { echo "stage 2 not done"; exit 1; }
$V dumpxml debian-loong64-test > $D/template.xml
python3 - $D/template.xml $D/domain.xml <<'EOF'
import sys
import xml.etree.ElementTree as ET
tree = ET.parse(sys.argv[1])
root = tree.getroot()
root.find("name").text = "aosc-desktop-test"
for tag in ("uuid", "description", "metadata"):
    element = root.find(tag)
    if element is not None:
        root.remove(element)
description = ET.Element("description")
description.text = ("Clean AOSC OS desktop 20261017 VM for testing the waydroid-desktop installer, "
                    "built from the official tarball. Baseline snapshot: clean-aosc-20261201.")
root.insert(1, description)
root.find("os/nvram").text = "/data/libvirt/nvram/aosc-desktop-test_VARS.fd"
disks = root.findall("devices/disk")
assert len(disks) == 1, disks
disks[0].find("source").set("file", "/data/libvirt/images/aosc-desktop-test.qcow2")
backing = disks[0].find("backingStore")
if backing is not None:
    disks[0].remove(backing)
interfaces = root.findall("devices/interface")
assert len(interfaces) == 1, interfaces
interfaces[0].find("mac").set("address", "52:54:00:64:00:15")
tree.write(sys.argv[2])
EOF
$V define $D/domain.xml
$V start $NAME
IP=""
for i in $(seq 1 60); do
    IP=$($V net-dhcp-leases default --mac $MAC 2>/dev/null | awk '/ipv4/ {print $5}' | cut -d/ -f1 | tail -1)
    [ -n "$IP" ] && break
    sleep 5
done
echo "lease: [$IP]"
[ -n "$IP" ] || exit 1
echo "$IP" > $D/ip
SSH="ssh -i $D/id_ed25519 -o UserKnownHostsFile=$D/known_hosts -o StrictHostKeyChecking=accept-new -o ConnectTimeout=5 -o BatchMode=yes"
for i in $(seq 1 40); do
    $SSH root@$IP true 2>/dev/null && break
    sleep 5
done
$SSH root@$IP 'uname -r; getconf PAGESIZE; head -1 /etc/os-release; systemctl is-active plasmalogin; sleep 20; loginctl list-sessions --no-legend; for s in $(loginctl list-sessions --no-legend | awk "{print \$1}"); do loginctl show-session $s -p Name -p Type -p Class -p State; done'
