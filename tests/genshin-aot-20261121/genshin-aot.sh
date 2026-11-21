#!/bin/sh
# On the device host as root, read-only: the AOT artifacts the running Genshin
# process maps (key, mapped bytes, artifact size and version), the largest
# artifacts of the store and the stored profiles.
S=/home/noctis/.local/share/waydroid/data/misc/berberis-aot
pid=$(pgrep -f '^com.miHoYo.ys.bilibili$' | head -1)
echo "main process: $pid"
awk '/berberis-aot\/.*\.aot/ {split($1, r, "-"); n = strtonum("0x" r[2]) - strtonum("0x" r[1]);
     bytes[$6] += n} END {for (f in bytes) print bytes[f], f}' /proc/$pid/maps | sort -rn |
while read bytes file; do
    key=$(basename $file .aot)
    size=$(stat -c %s $S/$key.aot 2>/dev/null)
    magic=$(head -c 8 $S/$key.aot 2>/dev/null)
    echo "mapped $bytes of $size $magic $key"
done | head -12
echo "artifacts mapped: $(grep -c 'berberis-aot/.*\.aot' /proc/$pid/maps) mappings,"\
     "$(grep 'berberis-aot/.*\.aot' /proc/$pid/maps | awk '{print $6}' | sort -u | wc -l) files"
echo "== largest artifacts in the store"
ls -lS $S/*.aot | head -3 | awk '{print $5, $9}'
echo "== profiles"
ls -l $S/*.profile 2>/dev/null | awk '{print $5, $6, $7, $8, $9}'
