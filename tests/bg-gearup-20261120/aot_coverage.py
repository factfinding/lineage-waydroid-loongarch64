#!/usr/bin/env python3
"""Read-only: how the JIT region starts of one library in a process relate
to the library's AOT artifact units. Finds the artifact by source size,
the load base from the perf map's hot regions and the app's JIT cache
windows, then classifies each JIT region start (by tier) as an AOT unit
start, inside a unit's executed range, inside a unit's source window only,
or outside every unit.
Usage: aot_coverage.py STORE LIB PERF_MAP WINDOW_LIST LIB_NAME"""
import bisect
import collections
import os
import struct
import sys

store, lib, perf_map, windows, name = sys.argv[1:6]
lib_size = os.path.getsize(lib)
data = open(lib, "rb").read()
phoff, = struct.unpack_from("<Q", data, 0x20)
phnum, = struct.unpack_from("<H", data, 0x38)
segments = []
for i in range(phnum):
    p_type, p_flags, p_offset, p_vaddr, _, p_filesz = struct.unpack_from("<IIQQQQ", data, phoff + i * 56)
    if p_type == 1 and p_flags & 1:
        segments.append((p_offset, p_vaddr, p_filesz))
exec_bytes = sum(n for _, _, n in segments)


def vaddr(offset):
    for o, v, n in segments:
        if o <= offset < o + n:
            return offset - o + v
    return None


artifacts = []
for f in os.listdir(store):
    if not f.endswith(".aot"):
        continue
    with open(os.path.join(store, f), "rb") as h:
        head = h.read(160)
    if len(head) < 160:
        continue
    magic, file_bytes, index_offset, units, chunks_offset, chunks, source_bytes, _ = struct.unpack_from("<8Q", head)
    if source_bytes == lib_size:
        artifacts.append((os.path.getmtime(os.path.join(store, f)), f, index_offset, units, file_bytes))
if not artifacts:
    sys.exit("no artifact with source size %d" % lib_size)
artifacts.sort()
mtime, f, index_offset, unit_count, file_bytes = artifacts[-1]
print(f"artifact {f}: {unit_count} units, {file_bytes / 2**20:.0f} MiB, library {lib_size / 2**20:.0f} MiB "
      f"(executable {exec_bytes / 2**20:.0f} MiB); {len(artifacts)} candidate(s)")
units = []
with open(os.path.join(store, f), "rb") as h:
    h.seek(index_offset)
    raw = h.read(unit_count * 112)
covered_guest = covered_source = 0
for i in range(unit_count):
    file_offset, va, source_offset, refs_offset, recovery_offset, chunk = struct.unpack_from("<6Q", raw, i * 112)
    source_size, guest_size, code_offset, code_size = struct.unpack_from("<4I", raw, i * 112 + 48)
    units.append((va, guest_size, source_size))
    covered_guest += guest_size
    covered_source += source_size
units.sort()
starts = [u[0] for u in units]
print(f"units cover {covered_guest / 2**20:.1f} MiB executed / {covered_source / 2**20:.1f} MiB windows "
      f"(with overlaps) of {exec_bytes / 2**20:.0f} MiB executable; median executed "
      f"{sorted(u[1] for u in units)[len(units) // 2]} B")

vaddrs = set()
for line in open(windows):
    v = vaddr(int(line.split()[0], 16))
    if v is not None:
        vaddrs.add(v)
regions = []
for line in open(perf_map, errors="replace"):
    p = line.split()
    if len(p) >= 3 and (name + "_") in p[2] and "_la64" in p[2] and "_0x" in p[2]:
        tier = p[2].split(name + "_")[1].split("_la64")[0]
        regions.append((tier, int(p[2].split("_0x")[-1].split("+")[0], 16)))
hot = [pc for tier, pc in regions if tier == "hot"]
votes = collections.Counter()
for h in hot[:200]:
    for v in vaddrs:
        votes[h - v] += 1
(base, count), = votes.most_common(1)
if count < 20:
    sys.exit("load base not found (best 0x%x with %d votes)" % (base, count))
print(f"load base 0x{base:x}; {len(regions)} JIT regions of {name}")


def classify(va):
    i = bisect.bisect_right(starts, va) - 1
    if i >= 0 and starts[i] == va:
        return "unit start"
    # Any unit (not only the closest) whose range contains va.
    best = None
    j = i
    while j >= 0 and va - starts[j] < 1024:
        u = units[j]
        if va < u[0] + u[1]:
            return "inside executed range"
        if va < u[0] + u[2]:
            best = "inside window only"
        j -= 1
    return best or "no unit"


result = collections.defaultdict(collections.Counter)
for tier, pc in regions:
    result[tier][classify(pc - base)] += 1
for tier, counter in sorted(result.items()):
    total = sum(counter.values())
    print(f"  {tier:9s} {total:7d}: " + ", ".join(f"{k} {v} ({v / total:.0%})" for k, v in counter.most_common()))
