#!/bin/sh
# Read-only: why libgeekbench.so is extracted, and how stale the AOT package inventory is.
H=/home/noctis/.local/share/waydroid/data
S=$H/misc/berberis-aot
echo "page size: $(getconf PAGESIZE)"
APK=$(find $H/app -maxdepth 3 -path "*parkdale*" -name split_config.arm64_v8a.apk | head -1)
python3 - "$APK" <<'EOF'
import struct, sys, zipfile
path = sys.argv[1]
with zipfile.ZipFile(path) as z, open(path, 'rb') as f:
    for info in z.infolist():
        if not info.filename.endswith('.so'):
            continue
        f.seek(info.header_offset)
        h = f.read(30)
        n, m = struct.unpack('<HH', h[26:30])
        data = info.header_offset + 30 + n + m
        f.seek(data)
        elf = f.read(64)
        phoff, = struct.unpack('<Q', elf[32:40])
        phnum, = struct.unpack('<H', elf[56:58])
        f.seek(data + phoff)
        aligns = set()
        for i in range(phnum):
            p = f.read(56)
            if struct.unpack('<I', p[:4])[0] == 1:
                aligns.add(struct.unpack('<Q', p[48:56])[0])
        print(info.filename, 'data offset', data, 'mod 4K', data % 4096, 'mod 16K', data % 16384,
              'PT_LOAD align', sorted(aligns))
EOF
echo "== inventory"
head -1 $S/packages; echo "rows $(($(wc -l < $S/packages) - 1))"
missing=0; total=0
for p in $(cut -f2 $S/packages | tail -n +2); do
  total=$((total + 1)); [ -e "$p" ] || [ -e "$H${p#/data}" ] || missing=$((missing + 1))
done
echo "inventory paths no longer present: $missing of $total"
A="lxc-attach -P /var/lib/waydroid/lxc -n waydroid --"
$A /system/bin/sh -c 'pm list packages -f -3' | sed 's/^package://; s/=[^=]*$//' > /root/pm-now.txt
new=0
while read -r apk; do
  grep -q -F "$apk" $S/packages || { new=$((new + 1)); echo "not in inventory: $apk"; }
done < /root/pm-now.txt
echo "third-party base.apk paths not in inventory: $new of $(wc -l < /root/pm-now.txt)"
