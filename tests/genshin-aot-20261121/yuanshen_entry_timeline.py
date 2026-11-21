#!/usr/bin/env python3
"""On the device host as root, read-only: when the first-gear JIT regions of
libyuanshen.so that start exactly at an AOT unit entry were installed. The
perf map is written in installation order, so each tenth of its lines is a
stretch of the run; the share of entry starts per tenth separates a startup
effect from a steady one. Also counts how many of them were installed more
than once. Usage: yuanshen_entry_timeline.py MAP HOST_PID ARTIFACT_KEY"""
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
_, _, _, _, chunks_offset, chunks, _, entries = struct.unpack_from("<8Q", blob)
base = chunks_offset + chunks * 32
entry_set = {struct.unpack_from("<Q", blob, base + i * 16)[0] for i in range(entries)}

lines = open(perf_map, errors="replace").read().splitlines()
LINE = re.compile(r"libyuanshen\.so_lite_la64(?:_prefix)?_0x([0-9a-f]+)\+")
tenths = collections.Counter()
lite = collections.Counter()
seen = collections.Counter()
for n, line in enumerate(lines):
    m = LINE.search(line)
    if not m:
        continue
    guest = int(m.group(1), 16)
    off = next((guest - lo + o for lo, hi, o in maps if lo <= guest < hi), None)
    t = n * 10 // len(lines)
    lite[t] += 1
    if off in entry_set:
        tenths[t] += 1
        seen[off] += 1
print("perf map lines %d; first-gear libyuanshen regions at a unit entry, per tenth:" % len(lines))
for t in range(10):
    print("  tenth %d: %6d of %6d lite regions (%4.1f%%)" % (
        t, tenths[t], lite[t], 100.0 * tenths[t] / max(lite[t], 1)))
print("distinct entry offsets %d, installed more than once %d" % (
    len(seen), sum(1 for v in seen.values() if v > 1)))
