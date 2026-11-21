#!/system/bin/sh
# Inside the container: the device field of guest libc mappings in running
# processes (apps included), against fstat of the path.
stat -c 'stat: dev=%d (hex %D) ino=%i' /system/lib64/arm64/libc.so
for maps in /proc/[0-9]*/maps; do
  line=$(grep -m1 'arm64/libc.so' "$maps" 2>/dev/null)
  [ -n "$line" ] || continue
  pid=${maps#/proc/}
  pid=${pid%/maps}
  echo "$(cat /proc/$pid/cmdline 2>/dev/null | tr '\0' ' ' | cut -c1-50) | $(echo "$line" | awk '{print $4, $5}')"
done | sort | uniq -c | head -20
