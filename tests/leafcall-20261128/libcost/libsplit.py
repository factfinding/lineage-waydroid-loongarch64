#!/usr/bin/env python3
"""Where a p14-prof.py capture spends its samples (dev box): per DSO, and
within generated code per region (perf map name), with the instruction
classes of p14-overhead.py. usage: libsplit.py GUEST_BINARY CAPTURE [TOP]"""
import bisect
import collections
import sys

binary, capture = sys.argv[1], sys.argv[2]
top = int(sys.argv[3]) if len(sys.argv) > 3 else 12
src = open("lineage-waydroid-loongarch64/tests/loop-inv-20261128/p14-overhead.py").read()
src = src[:src.index('print("%-30s %8s %7s  "')]
g = {"__name__": "p14overhead"}
sys.argv = ["p14-overhead.py", binary]
exec(compile(src, "p14-overhead.py", "exec"), g)
spans = g["spans_of"](capture, "")
starts = [s[0] for s in spans]
dso, per_region, per_ip, total = collections.Counter(), collections.Counter(), collections.Counter(), 0
for line in open(capture + "/samples.txt"):
    parts = line.split()
    if not parts:
        continue
    total += 1
    ip = int(parts[0], 16)
    i = bisect.bisect_right(starts, ip) - 1
    if i >= 0 and ip < spans[i][1]:
        per_region[i] += 1
        per_ip[ip] += 1
        dso["(generated code)"] += 1
    else:
        dso[parts[-1].strip("()").split("/")[-1] if len(parts) > 1 else "?"] += 1
print("samples %d" % total)
for name, n in dso.most_common(8):
    print("  %5.1f%%  %s" % (100.0 * n / total, name))
blob = open(capture + "/code.bin", "rb").read()
by = collections.Counter()
for i in per_region:
    start, end, r, _ = spans[i]
    if r.get("offset") is None:
        continue
    code = blob[r["offset"] + start - r["start"]:r["offset"] + end - r["start"]]
    for at, cls in g["classify"](g["disassemble"](code)):
        by[cls] += per_ip.get(start + at, 0)
counted = sum(by.values())
print("generated code by class: " + ", ".join(
    "%s %.0f%%" % (c, 100.0 * by[c] / max(counted, 1)) for c in g["CLASSES"] if by[c]))
print("hottest regions:")
for i, n in per_region.most_common(top):
    start, end, r, _ = spans[i]
    print("  %5.1f%%  %5d B  %s" % (100.0 * n / total, end - start, r["name"]))
