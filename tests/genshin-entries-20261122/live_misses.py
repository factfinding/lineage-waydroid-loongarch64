#!/usr/bin/env python3
"""Read-only, root on the device host: why the running Genshin still starts
JIT regions in libyuanshen.so although it has a version 2 AOT artifact.

Needs berberis.profiling=com.miHoYo.ys.bilibili when Genshin started (the
Berberis perf map lists every JIT region it installed). Each first-gear
region start in libyuanshen.so was an AOT lookup that missed. Starts are
classified against the artifact the process maps:

  at an entry          the lookup should have hit (lock contention, before
                       the artifact was bound, ...);
  outside every unit   a function the artifact does not cover;
  inside a unit, not an entry, then by how execution got there:
    cascade            another JIT region of this process ends there or
                       branches there (execution was already in JIT);
    cross-unit branch  a direct branch of another unit targets it (a
                       function window split into several units);
    loop head          a backward branch of its own unit targets it (AOT
                       code leaves at a back edge for a pending signal);
    other              by the instruction before it.

usage: live_misses.py [HOST_PID]   (default: the running Genshin)
       live_misses.py PERF_MAP MAPS ARTIFACT_KEY   (a saved session: its perf
           map, a copy of its /proc/PID/maps lines and the artifact it mapped)"""
import bisect
import collections
import os
import re
import struct
import subprocess
import sys

DATA = "/home/noctis/.local/share/waydroid/data"
STORE = DATA + "/misc/berberis-aot"
PKG = "com.miHoYo.ys.bilibili"
if len(sys.argv) == 4:
    perf_map, maps_file, saved_artifact = sys.argv[1:4]
    pid = nspid = "saved"
else:
    pid = sys.argv[1] if len(sys.argv) > 1 else subprocess.run(
        ["pgrep", "-f", "^%s$" % PKG], capture_output=True, text=True).stdout.split()[0]
    nspid = [l.split()[-1] for l in open("/proc/%s/status" % pid) if l.startswith("NSpid")][0]
    perf_map = "%s/data/%s/perf-%s.map" % (DATA, PKG, nspid)
    maps_file, saved_artifact = "/proc/%s/maps" % pid, None

# libyuanshen.so mappings (guest address -> file offset) and the artifact.
maps, guest_lib, aots = [], None, set()
for line in open(maps_file):
    f = line.split(None, 5)
    if len(f) < 6:
        continue
    path = f[5].strip()
    if path.endswith("/libyuanshen.so"):
        lo, hi = (int(x, 16) for x in f[0].split("-"))
        maps.append((lo, hi, int(f[2], 16)))
        guest_lib = path
    if path.endswith(".aot"):
        aots.add(os.path.basename(path))
maps.sort()
host_lib = DATA + guest_lib[len("/data"):]
code = open(host_lib, "rb").read()
artifact = saved_artifact or max(aots, key=lambda n: os.path.getsize(os.path.join(STORE, n)))
blob = open(os.path.join(STORE, artifact), "rb").read()
_, _, index, units, chunks_offset, chunks, _, entries = struct.unpack_from("<8Q", blob)
unit_ranges = sorted((struct.unpack_from("<Q", blob, index + i * 112)[0],
                      struct.unpack_from("<I", blob, index + i * 112 + 48)[0]) for i in range(units))
unit_starts = [u[0] for u in unit_ranges]
entry_base = chunks_offset + chunks * 32
entry_set = {struct.unpack_from("<Q", blob, entry_base + i * 16)[0] for i in range(entries)}


def file_offset(guest):
    for lo, hi, off in maps:
        if lo <= guest < hi:
            return guest - lo + off
    return None


def unit_of(off):
    i = bisect.bisect_right(unit_starts, off) - 1
    return i if i >= 0 and off < unit_ranges[i][0] + unit_ranges[i][1] else None


def word(off):
    return struct.unpack_from("<I", code, off)[0] if 0 <= off <= len(code) - 4 else None


def signed(value, bits):
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def direct_target(w, off):
    if (w & 0x7c000000) == 0x14000000:  # B, BL
        return off + signed(w & 0x3ffffff, 26) * 4, (w >> 31) != 0
    if (w & 0xff000010) == 0x54000000 or (w & 0x7e000000) == 0x34000000:
        return off + signed((w >> 5) & 0x7ffff, 19) * 4, False
    if (w & 0x7e000000) == 0x36000000:
        return off + signed((w >> 5) & 0x3fff, 14) * 4, False
    return None, False


def previous_kind(w):
    if w is None:
        return "unknown"
    if (w & 0xfc000000) == 0x94000000 or (w & 0xfffffc1f) == 0xd63f0000:
        return "after BL/BLR"
    if (w & 0xffe0001f) == 0xd4000001:
        return "after SVC"
    if (w & 0xfffffc1f) in (0xd61f0000, 0xd65f0000) or (w & 0xfc000000) == 0x14000000:
        return "after BR/RET/B"
    if (w & 0xff000010) == 0x54000000 or (w & 0x7e000000) in (0x34000000, 0x36000000):
        return "after a conditional branch"
    return "after an ordinary instruction"


# JIT regions of libyuanshen.so from the perf map.
LINE = re.compile(r"^\S+ \S+ .*libyuanshen\.so_(\w+?)_la64(?:_prefix)?_0x([0-9a-f]+)\+(\d+)$")
regions = []  # (tier, file offset, guest size)
for line in open(perf_map, errors="replace"):
    m = LINE.match(line.rstrip())
    if m:
        off = file_offset(int(m.group(2), 16))
        if off is not None:
            regions.append((m.group(1), off, int(m.group(3))))
tiers = collections.Counter(t for t, _, _ in regions)
lite = sorted({off for t, off, _ in regions if t == "lite"})
print("process %s (ns %s), artifact %s: %d units, %d entries" % (pid, nspid, artifact[:8], units, len(entry_set)))
print("libyuanshen.so JIT regions by tier:", dict(tiers), "; unique first-gear starts:", len(lite))

# Where JIT regions continue: their end (fall-through or budget) and the
# direct branches inside them that leave them.
continuations = set()
for _, off, size in regions:
    continuations.add(off + size)
    for o in range(off, off + size, 4):
        w = word(o)
        if w is None:
            continue
        target, call = direct_target(w, o)
        if target is not None and not call and not (off <= target < off + size):
            continuations.add(target)

# Direct branches of every unit: targets in another unit, and backward
# targets inside the unit.
cross, loop_heads = set(), set()
for i, (start, size) in enumerate(unit_ranges):
    for o in range(start, start + size, 4):
        w = word(o)
        if w is None:
            continue
        target, call = direct_target(w, o)
        if target is None or call:
            continue
        if start <= target < start + size:
            if target <= o:
                loop_heads.add(target)
        elif unit_of(target) is not None:
            cross.add(target)

classes = collections.Counter()
other = collections.Counter()
for off in lite:
    i = unit_of(off)
    if off in entry_set:
        kind = "at an entry (the lookup should have hit)"
    elif i is None:
        kind = "outside every unit"
    elif off in continuations:
        kind = "inside, cascade (another JIT region continues there)"
    elif off in cross:
        kind = "inside, cross-unit branch target"
    elif off in loop_heads:
        kind = "inside, loop head (back-edge exit, e.g. a pending signal)"
    else:
        kind = "inside, other"
        other[previous_kind(word(off - 4))] += 1
    classes[kind] += 1
total = len(lite)
print("\nfirst-gear starts in libyuanshen.so: %d" % total)
for kind, n in classes.most_common():
    print("  %7d %5.1f%%  %s" % (n, 100.0 * n / max(total, 1), kind))
for kind, n in other.most_common():
    print("            %7d  other: %s" % (n, kind))
print("\nunits with a direct branch into another unit: targets %d" % len(cross))
