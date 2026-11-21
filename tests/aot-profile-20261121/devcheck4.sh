#!/bin/sh
# On the device host: the device of the guest libc as each process's own mount
# namespace sees it (stat through /proc/PID/root), against its mapping.
for pid in $(pgrep -f 'com.android.vending|com.google.android.gms|init$' | head -4); do
  name=$(tr '\0' ' ' < /proc/$pid/cmdline | cut -c1-40)
  seen=$(stat -L -c '%D:%i' /proc/$pid/root/system/lib64/arm64/libc.so 2>&1)
  mapped=$(grep -m1 'arm64/libc.so' /proc/$pid/maps | awk '{print $4":"$5}')
  echo "$pid $name | stat $seen | mapping $mapped | mntns $(readlink /proc/$pid/ns/mnt)"
done
