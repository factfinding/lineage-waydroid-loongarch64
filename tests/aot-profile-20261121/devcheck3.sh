#!/system/bin/sh
# Inside the container: AOT artifacts mapped by running processes, and the
# devices of their guest library mappings.
for maps in /proc/[0-9]*/maps; do
  pid=${maps#/proc/}
  pid=${pid%/maps}
  artifacts=$(grep -c 'berberis-aot/.*\.aot' "$maps" 2>/dev/null)
  [ "$artifacts" -gt 0 ] 2>/dev/null || continue
  name=$(cat /proc/$pid/cmdline 2>/dev/null | tr '\0' ' ' | cut -c1-45)
  devs=$(grep 'lib64/arm64/' "$maps" | awk '{print $4}' | sort -u | tr '\n' ' ')
  echo "$name | aot mappings $artifacts | arm64 lib devices $devs"
done | head -12
mount | grep -E 'waydroid|rootfs| / ' | head -5
