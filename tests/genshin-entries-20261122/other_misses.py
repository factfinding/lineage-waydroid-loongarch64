#!/usr/bin/env python3
"""Read-only, root on the device host: features of the misses that
live_misses.py leaves as "inside, other" (not at an entry, not where another
JIT region of the process ends or branches to, not a cross-unit target, not
a loop head).

usage: other_misses.py [HOST_PID]"""
import collections
import sys

pid_args = sys.argv[1:]
sys.argv = ["live_misses.py"] + pid_args
exec(open("/root/live_misses.py").read())

forward_targets = set()
for i, (start, size) in enumerate(unit_ranges):
    for o in range(start, start + size, 4):
        w = word(o)
        if w is None:
            continue
        target, call = direct_target(w, o)
        if target is not None and not call and o < target < start + size and target >= start:
            forward_targets.add(target)

# Ranges of all JIT regions of the process in libyuanshen.so.
spans = sorted((off, off + size) for _, off, size in regions)
starts = [s for s, _ in spans]


def covered(off):
    # Another region covers off without starting there.
    import bisect
    i = bisect.bisect_right(starts, off - 1) - 1
    best = 0
    while i >= 0 and spans[i][0] > off - 4096:
        if spans[i][0] < off < spans[i][1]:
            return True
        i -= 1
    return False


def detail(w):
    if w is None:
        return "unknown"
    if (w & 0xffe0001f) == 0xd4000001:
        return "SVC"
    if (w & 0xfff00000) == 0xd5300000:
        return "MRS (system register read, e.g. CNTVCT)"
    if (w & 0xfff80000) == 0xd5080000:
        return "SYS (cache maintenance)"
    if (w & 0xfffff01f) == 0xd503301f:
        return "barrier (DMB/DSB/ISB)"
    if (w & 0xfffff01f) == 0xd503201f:
        return "hint (NOP/YIELD/BTI/PAC)"
    if (w & 0x0a000000) == 0x08000000:
        return "load/store"
    if (w & 0x1c000000) == 0x10000000:
        return "data processing (immediate)"
    if (w & 0x0e000000) == 0x0a000000:
        return "data processing (register)"
    if (w & 0x0e000000) == 0x0e000000:
        return "SIMD/FP"
    if (w & 0xff000010) == 0x54000000 or (w & 0x7e000000) in (0x34000000, 0x36000000):
        return "conditional branch"
    if (w & 0xfffffc1f) in (0xd61f0000, 0xd65f0000) or (w & 0xfc000000) == 0x14000000:
        return "BR/RET/B"
    return "other"


others = [off for off in lite
          if off not in entry_set and unit_of(off) is not None and off not in continuations
          and off not in cross and off not in loop_heads]
features = collections.Counter()
prev = collections.Counter()
for off in others:
    fwd = off in forward_targets
    cov = covered(off)
    features[("forward branch target" if fwd else "no branch reaches it") + ", " +
             ("inside another JIT region" if cov else "not inside any JIT region")] += 1
    if not fwd:
        prev[detail(word(off - 4))] += 1
print("\n'inside, other': %d" % len(others))
for k, n in features.most_common():
    print("  %7d %5.1f%%  %s" % (n, 100.0 * n / len(others), k))
print("  not a branch target, by the instruction before it:")
for k, n in prev.most_common():
    print("    %7d  %s" % (n, k))
