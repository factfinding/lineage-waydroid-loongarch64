#!/usr/bin/env python3
"""Offline: why a saved app-profile capture ran JIT regions in a library that
has an AOT artifact. This is tests/genshin-entries-20261122/live_misses.py for
a capture of ap-capture.py, which keeps the perf map and the sampled JIT
regions but not /proc/PID/maps.

Every JIT region start of the library is an AOT lookup that missed (or a
start the persistent JIT cache had from an earlier miss). Starts are
classified against the artifact:

  at an entry          the lookup should have hit (source bytes, busy, epoch);
  outside every unit   in a short gap between units (an instruction the
                       unified backend does not support, or a dropped
                       window), or in a function the artifact leaves out;
  inside a unit, not an entry, by how execution got there:
    cascade            another JIT region of the process ends there or
                       branches there (execution was already in JIT);
    loop head          a backward branch of its own unit targets it (AOT
                       code leaves at a back edge for a pending signal);
    other              by the instruction before it (in Genshin these were
                       interpreter batch boundaries: a cascade through the
                       interpreter, which the perf map does not list).

The classes are counted once per unique first-gear start and weighted by the
JIT samples of the regions that start there (all tiers).

It also reports how much of the executable segments the units cover, and
compares the instruction words the interpreter logged (hot-interpreter lines
of ap-TAG.logcat: live guest memory) with the library file.

usage: jit_misses.py CAPTURE_PREFIX LIB ARTIFACT [OBJDUMP_DIR]
  CAPTURE_PREFIX  .../ap-TAG: reads ap-TAG.jit.json, ap-TAG.logcat and the
                  main process's ap-TAG.perf-NSPID.map
  LIB             the guest library file the process mapped
  ARTIFACT        its whole artifact
  OBJDUMP_DIR     llvm-objcopy and llvm-objdump with AArch64: also counts the
                  words that do not decode, in the gaps and in the units
The load bias is the page-aligned one at which the most logged interpreter
words equal the file's (with fewer than three, the one at which the most
first-gear regions end in a control transfer; a weak test, because region
bundles run on through conditional branches).
"""
import bisect
import collections
import json
import os
import random
import re
import struct
import subprocess
import sys
import tempfile

prefix, lib_path, artifact_path = sys.argv[1:4]
objdump_dir = sys.argv[4] if len(sys.argv) > 4 else None
lib_name = os.path.basename(lib_path)
code = open(lib_path, "rb").read()

# Executable PT_LOAD segments: (vaddr, file offset, size).
e_phoff, = struct.unpack_from("<Q", code, 0x20)
e_phentsize, e_phnum = struct.unpack_from("<HH", code, 0x36)
segments = []
for i in range(e_phnum):
    p_type, p_flags, p_offset, p_vaddr, _, p_filesz = struct.unpack_from(
        "<IIQQQQ", code, e_phoff + i * e_phentsize)
    if p_type == 1 and p_flags & 1:
        segments.append((p_vaddr, p_offset, p_filesz))
segments.sort()


def file_offset(vaddr):
    for v, o, n in segments:
        if v <= vaddr < v + n:
            return vaddr - v + o
    return None


def word(off):
    return struct.unpack_from("<I", code, off)[0] if off is not None and 0 <= off <= len(code) - 4 else None


def signed(value, bits):
    return value - (1 << bits) if value & (1 << (bits - 1)) else value


def direct_target(w, off):
    if (w & 0x7c000000) == 0x14000000:  # B, BL
        return off + signed(w & 0x3ffffff, 26) * 4, (w >> 31) != 0
    if (w & 0xff000010) == 0x54000000 or (w & 0x7e000000) == 0x34000000:  # B.cond, CBZ
        return off + signed((w >> 5) & 0x7ffff, 19) * 4, False
    if (w & 0x7e000000) == 0x36000000:  # TBZ
        return off + signed((w >> 5) & 0x3fff, 14) * 4, False
    return None, False


def transfers(w):
    return w is not None and (direct_target(w, 0)[0] is not None or
                              (w & 0xfffffc1f) in (0xd61f0000, 0xd63f0000, 0xd65f0000) or
                              (w & 0xffe0001f) == 0xd4000001)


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


# The artifact: units (source file offset, source size) and entries.
blob = open(artifact_path, "rb").read()
_, file_bytes, index, units, chunks_offset, chunks, source_bytes, entries = struct.unpack_from("<8Q", blob)
assert len(blob) == file_bytes and source_bytes == len(code), "artifact and library do not match"
unit_ranges = []
delta = collections.Counter()
for i in range(units):
    off, vaddr = struct.unpack_from("<QQ", blob, index + i * 112)
    size, = struct.unpack_from("<I", blob, index + i * 112 + 48)
    unit_ranges.append((off, size))
    delta[off - (file_offset(vaddr) or 0)] += 1
unit_ranges.sort()
unit_starts = [u[0] for u in unit_ranges]
entry_base = chunks_offset + chunks * 32
entry_set = {struct.unpack_from("<Q", blob, entry_base + i * 16)[0] for i in range(entries)}
assert list(delta) == [0], "unit offsets are not library file offsets: %s" % delta.most_common(3)


def unit_of(off):
    i = bisect.bisect_right(unit_starts, off) - 1
    return i if i >= 0 and off < unit_ranges[i][0] + unit_ranges[i][1] else None


def gap_of(off):
    """Bytes between the unit before off and the unit after it."""
    i = bisect.bisect_right(unit_starts, off)
    prev_end = unit_ranges[i - 1][0] + unit_ranges[i - 1][1] if i > 0 else 0
    next_start = unit_starts[i] if i < len(unit_starts) else len(code)
    return next_start - prev_end


# JIT regions of the library, from the main process's perf map.
jit = json.load(open(prefix + ".jit.json"))
perf_map = "%s.perf-%s.map" % (prefix, jit["nspid"])
NAME = re.compile(re.escape(lib_name) + r"_(\w+?)_la64(?:_prefix)?_0x([0-9a-f]+)\+(\d+)$")
regions = []  # (tier, guest, guest size)
for line in open(perf_map, errors="replace"):
    parts = line.rstrip("\n").split(" ", 2)
    m = NAME.search(parts[2]) if len(parts) == 3 else None
    if m:
        regions.append((m.group(1), int(m.group(2), 16), int(m.group(3))))
lite = [(g, n) for t, g, n in regions if t == "lite"]
assert lite, "no first-gear regions of %s in %s" % (lib_name, perf_map)

# The load bias.
lo = min(v for v, _, _ in segments)
hi = max(v + n for v, _, n in segments)
gmin = min(g for g, _ in lite)
gmax = max(g + n for g, n in lite)
candidates = [b for b in range((gmax - hi) // 4096 * 4096, gmin - lo + 1, 4096) if b >= 0]
HOT = re.compile(r"^\S+ \S+\s+%s\s.*hot-interpreter .*pc=0x([0-9a-f]+) insn=0x([0-9a-f]+)" % jit["nspid"])
logged = set()
if os.path.exists(prefix + ".logcat"):
    for line in open(prefix + ".logcat", errors="replace"):
        m = HOT.match(line)
        if m:
            p = int(m.group(1), 16)
            if gmin - (hi - lo) <= p < gmax + (hi - lo):
                logged.add((p, int(m.group(2), 16)))
score = collections.Counter()
for b in candidates:
    score[b] = sum(word(file_offset(p - b)) == w for p, w in logged)
if score and score.most_common(1)[0][1] >= 3:
    bias, n = score.most_common(1)[0]
    print("%s: bias %#x (%d of %d logged interpreter words in range equal the file's)" % (
        lib_name, bias, n, len(logged)))
else:
    sample = random.Random(1).sample(lite, min(400, len(lite)))
    best = max((sum(transfers(word(file_offset(g - b + n - 4))) for g, n in sample), b)
               for b in candidates)
    bias = best[1]
    print("%s: bias %#x (weak: %d of %d sampled first-gear regions end in a control transfer)" % (
        lib_name, bias, best[0], len(sample)))


def to_file(guest):
    return file_offset(guest - bias)


# Where JIT regions continue: their end and the direct branches leaving them.
continuations = set()
for _, g, n in regions:
    off = to_file(g)
    if off is None:
        continue
    continuations.add(off + n)
    for o in range(off, off + n, 4):
        w = word(o)
        if w is None:
            continue
        target, call = direct_target(w, o)
        if target is not None and not call and not (off <= target < off + n):
            continuations.add(target)

# Backward branch targets inside the units that contain starts.
starts = {}
for t, g, n in regions:
    off = to_file(g)
    if off is not None:
        starts.setdefault(off, set()).add(t)
loop_heads = set()
for i in sorted({unit_of(o) for o in starts} - {None}):
    start, size = unit_ranges[i]
    for o in range(start, start + size, 4):
        w = word(o)
        target, call = direct_target(w, o) if w is not None else (None, False)
        if target is not None and not call and start <= target <= o:
            loop_heads.add(target)

GAP = 64  # A gap of at most 16 instructions between units.
holes = collections.Counter()


def classify(off):
    if off in entry_set:
        return "at an entry (the lookup should have hit)"
    if unit_of(off) is None:
        if gap_of(off) <= GAP:
            holes[word(off)] += 1
            return "outside, a short gap between units (unsupported or dropped)"
        return "outside, in code the artifact leaves out"
    if off in continuations:
        return "inside, cascade (another JIT region continues there)"
    if off in loop_heads:
        return "inside, loop head (back-edge exit, e.g. a pending signal)"
    return "inside, other: " + previous_kind(word(off - 4))


kinds = {off: classify(off) for off in starts}
lite_offsets = sorted({to_file(g) for g, _ in lite} - {None})
tiers = collections.Counter(t for t, _, _ in regions)
print("JIT regions by tier: %s; unique first-gear starts %d; units %d, entries %d" % (
    dict(tiers), len(lite_offsets), units, len(entry_set)))

by_start = collections.Counter(kinds[o] for o in lite_offsets)
# JIT samples of the regions that start in the library (all tiers).
samples = collections.Counter()
samples_tier = collections.defaultdict(collections.Counter)
unmatched = 0
for r in jit["regions"]:
    m = NAME.search(r["name"])
    if not m:
        continue
    off = to_file(int(m.group(2), 16))
    if off not in kinds:
        unmatched += r["samples"]
        continue
    samples[kinds[off]] += r["samples"]
    samples_tier[kinds[off]][m.group(1)] += r["samples"]
total_starts = len(lite_offsets)
total_samples = sum(samples.values())
print("\n%-64s %16s %22s" % ("", "first-gear starts", "JIT samples (all tiers)"))
for kind in sorted(set(by_start) | set(samples), key=lambda k: -samples[k]):
    print("%-64s %8d %6.1f%% %8d %6.1f%%  %s" % (
        kind, by_start[kind], 100.0 * by_start[kind] / total_starts, samples[kind],
        100.0 * samples[kind] / max(total_samples, 1),
        ", ".join("%s %d" % kv for kv in samples_tier[kind].most_common())))
print("JIT samples %d (regions without a classified start: %d)" % (total_samples, unmatched))
if holes:
    print("\nfile words at short-gap starts (%d distinct):" % len(holes))
    print("  " + " ".join("%08x:%d" % (w or 0, n) for w, n in holes.most_common(20)))

# Unit coverage of the executable segments, and the gaps between units.
gaps = []
covered = 0
for v, o, n in segments:
    i = bisect.bisect_left(unit_starts, o)
    at = o
    while i < len(unit_ranges) and unit_ranges[i][0] < o + n:
        s, size = unit_ranges[i]
        if s > at:
            gaps.append((at, s - at))
        covered += min(s + size, o + n) - max(s, o)
        at = max(at, s + size)
        i += 1
    if at < o + n:
        gaps.append((at, o + n - at))
exec_bytes = sum(n for _, _, n in segments)
short = [g for g in gaps if g[1] <= GAP]
print("\nunits cover %.1f of %.1f MB of executable segments (%.1f%%); gaps %d (%.1f MB), "
      "of which %d of at most %d bytes (%.1f MB)" % (
          covered / 1e6, exec_bytes / 1e6, 100.0 * covered / exec_bytes, len(gaps),
          sum(n for _, n in gaps) / 1e6, len(short), GAP, sum(n for _, n in short) / 1e6))

# Live words (interpreter log) against the file.
same = [(p, w) for p, w in logged if word(to_file(p)) == w]
differ = [(p, w) for p, w in logged if to_file(p) is not None and word(to_file(p)) != w]
print("logged interpreter words in the library: %d equal the file, %d differ%s" % (
    len(same), len(differ), "".join(
        "\n  file offset %#x: live %08x, file %08x, %s" % (
            to_file(p), w, word(to_file(p)),
            "inside a unit" if unit_of(to_file(p)) is not None else "in a gap")
        for p, w in sorted(differ)[:12])))


def undecodable(ranges, limit=4 << 20):
    data = b"".join(code[o:o + n] for o, n in ranges)[:limit]
    tmp = tempfile.mkdtemp(prefix="jit-misses-")
    path = os.path.join(tmp, "w.bin")
    open(path, "wb").write(data)
    subprocess.run([objdump_dir + "/llvm-objcopy", "-I", "binary", "-O", "elf64-littleaarch64",
                    path, path + ".o"], check=True)
    out = subprocess.run([objdump_dir + "/llvm-objdump", "-D", "-j", ".data", "--no-show-raw-insn",
                          path + ".o"], capture_output=True, text=True, check=True).stdout
    lines = [l for l in out.splitlines() if re.match(r"^\s*[0-9a-f]+:", l)]
    return 100.0 * sum("<unknown>" in l for l in lines) / max(len(lines), 1), len(lines)


if objdump_dir:
    print("words that do not decode: in short gaps %.1f%% of %d, in all gaps %.1f%% of %d, "
          "in units %.1f%% of %d (first 4 MiB of each)" % (
              undecodable(short) + undecodable(gaps) + undecodable(unit_ranges)))
