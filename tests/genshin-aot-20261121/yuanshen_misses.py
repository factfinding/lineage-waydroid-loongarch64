#!/usr/bin/env python3
"""On the device host as root, read-only: why the first-gear JIT regions of
libyuanshen.so in a profiled Genshin process were not AOT hits. Each region
start of perf-PID.map is converted to a file offset through the live
process's mappings and classified against the version 2 artifact it maps:
an entry of a unit (an AOT lookup there should hit), inside a unit but not
an entry, or outside every unit (a function the profile did not select).
Usage: yuanshen_misses.py MAP HOST_PID ARTIFACT_KEY"""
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
maps.sort()


def file_offset(guest):
    for lo, hi, off in maps:
        if lo <= guest < hi:
            return guest - lo + off
    return None


with open("%s/%s.aot" % (S, key), "rb") as f:
    blob = f.read()
magic, file_bytes, index, units, chunks_offset, chunks, source_bytes, entries = struct.unpack_from(
    "<8Q", blob)
unit_ranges = sorted((struct.unpack_from("<Q", blob, index + i * 112)[0],
                      struct.unpack_from("<I", blob, index + i * 112 + 48)[0]) for i in range(units))
unit_starts = [u[0] for u in unit_ranges]
entry_base = chunks_offset + chunks * 32
entry_offsets = [struct.unpack_from("<Q", blob, entry_base + i * 16)[0] for i in range(entries)]
entry_set = set(entry_offsets)
print("artifact %s: units %d, entries %d, entry table at %d of %d bytes" % (
    key[:8], units, entries, entry_base, len(blob)))

LINE = re.compile(r"libyuanshen\.so_(lite|hot|cached|preloaded)_la64(?:_prefix)?_0x([0-9a-f]+)\+(\d+)$")
classes = collections.defaultdict(collections.Counter)
unresolved = 0
for line in open(perf_map, errors="replace"):
    m = LINE.search(line.rstrip())
    if not m:
        continue
    tier, guest = m.group(1), int(m.group(2), 16)
    off = file_offset(guest)
    if off is None:
        unresolved += 1
        continue
    i = bisect.bisect_right(unit_starts, off) - 1
    inside = i >= 0 and off < unit_ranges[i][0] + unit_ranges[i][1]
    if off in entry_set:
        kind = "an entry of a unit"
    elif inside:
        kind = "inside a unit, not an entry"
    else:
        kind = "outside every unit"
    classes[tier][kind] += 1

print("unresolved addresses:", unresolved)
for tier in ("lite", "hot", "cached", "preloaded"):
    c = classes.get(tier)
    if not c:
        continue
    total = sum(c.values())
    print("%s: %d regions" % (tier, total))
    for kind, n in c.most_common():
        print("  %7d %5.1f%%  %s" % (n, 100.0 * n / total, kind))
