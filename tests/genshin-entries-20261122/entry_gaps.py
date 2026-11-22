#!/usr/bin/env python3
"""Offline, read-only (root on the device host): which recorded AOT misses of
a profiled library would still miss with its current version 2 artifact.

The profile (<store>/<key>.profile) holds the file offsets where the app
looked an AOT unit up and missed, so JIT started there. Each offset is
classified against the artifact's units and entry table:
  - an entry: a lookup there hits now (it missed before its function was
    compiled);
  - inside a unit, not an entry: it still misses;
  - outside every unit.
Offsets inside a unit are classified further by the ARM64 instruction before
them in the library (a call's return point, after SVC, after an
unconditional transfer, or after an ordinary instruction they fall through
from) and by whether a direct branch inside their unit targets them
(FunctionUnitEntries makes a leader an entry only if nothing in the window
reaches it).

usage: entry_gaps.py LIBRARY ARTIFACT PROFILE
  LIBRARY   host path of the ARM64 ELF (an extracted library)
  ARTIFACT  host path of its version 2 artifact (<store>/<key>.aot)
  PROFILE   host path of its profile (<store>/<key>.profile)"""
import bisect
import collections
import struct
import sys

library, artifact, profile = sys.argv[1:4]
code = open(library, "rb").read()
blob = open(artifact, "rb").read()
magic, file_bytes, index, units, chunks_offset, chunks, source_bytes, entries = struct.unpack_from(
    "<8Q", blob)
unit_ranges = sorted((struct.unpack_from("<Q", blob, index + i * 112)[0],
                      struct.unpack_from("<I", blob, index + i * 112 + 48)[0]) for i in range(units))
unit_starts = [u[0] for u in unit_ranges]
entry_base = chunks_offset + chunks * 32
entry_set = {struct.unpack_from("<Q", blob, entry_base + i * 16)[0] for i in range(entries)}
data = open(profile, "rb").read()
_, count, compiled, _ = struct.unpack_from("<4Q", data)
offsets = struct.unpack_from("<%dQ" % count, data, 32)
print("artifact: %d units, %d entries, %.1f MiB of guest code" % (
    units, entries, sum(s for _, s in unit_ranges) / 2**20))
print("profile: %d offsets (%d when last compiled)" % (count, compiled))


def word(off):
    return struct.unpack_from("<I", code, off)[0] if 0 <= off <= len(code) - 4 else None


def signed(value, bits):
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def direct_target(w, off):
    if (w & 0x7c000000) == 0x14000000:  # B, BL
        return off + signed(w & 0x3ffffff, 26) * 4
    if (w & 0xff000010) == 0x54000000 or (w & 0x7e000000) == 0x34000000:  # B.cond, CBZ/CBNZ
        return off + signed((w >> 5) & 0x7ffff, 19) * 4
    if (w & 0x7e000000) == 0x36000000:  # TBZ/TBNZ
        return off + signed((w >> 5) & 0x3fff, 14) * 4
    return None


def previous_kind(w):
    if w is None:
        return "unknown"
    if (w & 0xfc000000) == 0x94000000 or (w & 0xfffffc1f) == 0xd63f0000:
        return "call return point (after BL/BLR)"
    if (w & 0xffe0001f) == 0xd4000001:
        return "after SVC"
    if (w & 0xfffffc1f) in (0xd61f0000, 0xd65f0000) or (w & 0xfc000000) == 0x14000000:
        return "after BR/RET/B (no fall-through)"
    if (w & 0xfffffc00) in (0xd71f0800, 0xd71f0c00) or (w & 0xfffffbff) == 0xd65f0bff:
        return "after BR/RET/B (no fall-through)"  # Pointer-authenticated BRAA/RETAA.
    if (w & 0xff000010) == 0x54000000 or (w & 0x7e000000) in (0x34000000, 0x36000000):
        return "after a conditional branch (fall-through)"
    return "after an ordinary instruction (fall-through)"


targets_of = {}


def unit_targets(i):
    if i not in targets_of:
        start, size = unit_ranges[i]
        found = set()
        for off in range(start, start + size, 4):
            w = word(off)
            t = direct_target(w, off) if w is not None else None
            if t is not None and start <= t < start + size and (w & 0xfc000000) != 0x94000000:
                found.add(t)
        targets_of[i] = found
    return targets_of[i]


classes = collections.Counter()
inside = collections.Counter()
inside_units = collections.Counter()
for off in offsets:
    i = bisect.bisect_right(unit_starts, off) - 1
    in_unit = i >= 0 and off < unit_ranges[i][0] + unit_ranges[i][1]
    if off in entry_set:
        classes["an entry (hits now)"] += 1
        continue
    if not in_unit:
        classes["outside every unit"] += 1
        continue
    classes["inside a unit, not an entry (still misses)"] += 1
    kind = previous_kind(word(off - 4))
    target = off in unit_targets(i)
    inside[(kind, target)] += 1
    inside_units[i] += 1

total = len(offsets)
print("\nall %d profile offsets:" % total)
for kind, n in classes.most_common():
    print("  %8d %5.1f%%  %s" % (n, 100.0 * n / total, kind))
missing = sum(inside.values())
print("\nthe %d inside a unit, not an entry, by the instruction before them:" % missing)
by_kind = collections.Counter()
for (kind, target), n in inside.items():
    by_kind[kind] += n
for kind, n in by_kind.most_common():
    hit = inside[(kind, True)]
    print("  %8d %5.1f%%  %s; %d of them also a direct branch target in the unit" % (
        n, 100.0 * n / missing, kind, hit))
rule = by_kind["call return point (after BL/BLR)"] + by_kind["after SVC"]
print("\nfixed by making every call return point and post-SVC offset an entry: %d (%.1f%%)" % (
    rule, 100.0 * rule / missing if missing else 0))
print("needing the profile offsets as entries: %d (%.1f%%)" % (
    missing - rule, 100.0 * (missing - rule) / missing if missing else 0))
print("units with offsets that still miss: %d of %d; most in one unit: %d" % (
    len(inside_units), units, max(inside_units.values()) if inside_units else 0))
