#!/bin/bash
# Read-only summary of the Berberis AOT repository, from the host side (root).
# Also kills the leftover in-container ls/find from an aborted listing.
for p in $(pgrep -f 'cd /data/misc/berberis-aot'); do
    [ "$p" != "$$" ] && kill $p 2>/dev/null && echo "killed leftover $p"
done
R=/home/noctis/.local/share/waydroid/data/misc/berberis-aot
cd $R || exit 1
LIB=/var/lib/waydroid/overlay_rw/system/system/lib64/libberberis_arm64.so
echo "library mtime: $(stat -c %y $LIB | cut -c1-19)"
echo "== top level =="
for d in */; do
    n=$(find "$d" -maxdepth 1 | wc -l)
    s=$(du -sh "$d" 2>/dev/null | cut -f1)
    echo "$d entries=$((n - 1)) size=$s"
done
ls -p | grep -v / | head -20
echo "== files by modification time (after the 16:13 deploy vs before) =="
since=$(date -d '2026-11-15 16:13' +%s)
find . -type f -printf '%T@ %s %p\n' 2>/dev/null | awk -v t=$since '
    { if ($1 >= t) { nn++; sn += $2 } else { no++; so += $2 } }
    END { printf "new: %d files %.1f MiB; old: %d files %.1f MiB\n", nn, sn/1048576, no, so/1048576 }'
echo "== newest 10 =="
find . -type f -newermt '2026-11-15 16:13' -printf '%TH:%TM %s %p\n' 2>/dev/null | sort | tail -10
echo "== new files per 15 min =="
find . -type f -newermt '2026-11-15 16:13' -printf '%TH:%TM\n' 2>/dev/null | awk -F: '{ printf "%s:%02d\n", $1, int($2/15)*15 }' | sort | uniq -c
