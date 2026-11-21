#!/usr/bin/env python3
"""On the device host as root, read-only: the sizes of the AOT units whose
entries still became first-gear JIT regions of libyuanshen.so, against all
units. CaptureCodeSourceRecord rejects more than kMaxRegionBytes (1024), and
the unit loader verifies a whole unit with it.
Usage: yuanshen_unit_sizes.py MAP HOST_PID ARTIFACT_KEY"""
import bisect
import collections
import re
import struct
import sys

perf_map, pid, key = sys.argv[1], sys.argv[2], sys.argv[3]
S = "/home/noctis/.local/share/waydroid/data/misc/berberis-aot"
maps = []
for line in open("/proc/%s/maps" % pid):
    f = line.split(None, 5)
    if len(f) == 6 and f[5].rstrip().endswith("/libyuanshen.so"):
        lo, hi = (int(x, 16) for x in f[0].split("-"))
        maps.append((lo, hi, int(f[2], 16)))
with open("%s/%s.aot" % (S, key), "rb") as f:
    blob = f.read()
_, _, index, units, chunks_offset, chunks, _, entries = struct.unpack_from("<8Q", blob)
unit_list = sorted((struct.unpack_from("<Q", blob, index + i * 112)[0],
                    struct.unpack_from("<I", blob, index + i * 112 + 48)[0]) for i in range(units))
starts = [u[0] for u in unit_list]
base = chunks_offset + chunks * 32
entry_set = {struct.unpack_from("<Q", blob, base + i * 16)[0] for i in range(entries)}

big = sum(1 for _, size in unit_list if size > 1024)
print("units %d, larger than 1024 bytes %d (%.1f%%), their bytes %.1f%% of all" % (
    units, big, 100.0 * big / units,
    100.0 * sum(s for _, s in unit_list if s > 1024) / sum(s for _, s in unit_list)))
missed = collections.Counter()
LINE = re.compile(r"libyuanshen\.so_lite_la64(?:_prefix)?_0x([0-9a-f]+)\+")
for line in open(perf_map, errors="replace"):
    m = LINE.search(line)
    if not m:
        continue
    guest = int(m.group(1), 16)
    off = next((guest - lo + o for lo, hi, o in maps if lo <= guest < hi), None)
    if off is None or off not in entry_set:
        continue
    i = bisect.bisect_right(starts, off) - 1
    missed["unit > 1024 bytes" if unit_list[i][1] > 1024 else "unit <= 1024 bytes"] += 1
print("first-gear JIT regions at a unit entry:", dict(missed))
