#!/usr/bin/env python3
"""Host code of the sampled AOT units and JIT regions of a p14-prof.py
capture, with samples and the p14-overhead.py class per instruction (dev box,
from ~/aosp-la64).
usage: unitdump.py CAPTURE STORE GUEST_BINARY [MIN_SAMPLES]"""
import bisect
import collections
import sys

capture, store, binary = sys.argv[1:4]
minimum = int(sys.argv[4]) if len(sys.argv) > 4 else 5
src = open("lineage-waydroid-loongarch64/tests/loop-inv-20261128/p14-overhead.py").read()
src = src[:src.index('print("%-30s %8s %7s  "')]
g = {"__name__": "p14overhead"}
sys.argv = ["p14-overhead.py", binary]
exec(compile(src, "p14-overhead.py", "exec"), g)

spans = g["spans_of"](capture, store)
starts = [s[0] for s in spans]
samples = collections.Counter()
total = 0
for line in open(capture + "/samples.txt"):
    parts = line.split(None, 1)
    if parts:
        total += 1
        samples[int(parts[0], 16)] += 1
per_span = collections.Counter()
for ip, n in samples.items():
    i = bisect.bisect_right(starts, ip) - 1
    if i >= 0 and ip < spans[i][1]:
        per_span[i] += n
blob = open(capture + "/code.bin", "rb").read()
print("samples %d" % total)
for i, n in per_span.most_common():
    if n < minimum:
        break
    start, end, r, label = spans[i]
    code = blob[r["offset"] + start - r["start"]:r["offset"] + end - r["start"]]
    insns = g["disassemble"](code)
    classes = dict(g["classify"](insns))
    by = collections.Counter()
    for at, op, ops in insns:
        by[classes[at]] += samples.get(start + at, 0)
    print("\n=== %s: %d samples (%.1f%%), %d bytes, %d insns; %s" % (
        label, n, 100.0 * n / total, end - start, len(insns),
        ", ".join("%s %d" % kv for kv in by.most_common())))
    for at, op, ops in insns:
        s = samples.get(start + at, 0)
        print("%6s %5x  %-10s %-14s %s" % (s or "", at, classes[at], op, ", ".join(ops)))
