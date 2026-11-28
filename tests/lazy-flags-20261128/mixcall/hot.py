#!/usr/bin/env python3
"""Per-instruction samples of the hottest generated spans of p14-prof.py
captures (dev box). usage: hot.py GUEST_BINARY CAPTURE[:STORE] [SPANS]"""
import bisect
import collections
import sys

sys.argv = [sys.argv[0], sys.argv[1]] + sys.argv[2:]
binary, spec = sys.argv[1], sys.argv[2]
count = int(sys.argv[3]) if len(sys.argv) > 3 else 3
src = open("lineage-waydroid-loongarch64/tests/loop-inv-20261128/p14-overhead.py").read()
# Only the definitions, not the report at the end.
src = src[:src.index('print("%-30s %8s %7s  "')]
g = {"__name__": "p14overhead"}
sys.argv = ["p14-overhead.py", binary]
exec(compile(src, "p14-overhead.py", "exec"), g)
capture, _, store = spec.partition(":")
spans = g["spans_of"](capture, store)
starts = [s[0] for s in spans]
per_ip, total = collections.Counter(), 0
for line in open(capture + "/samples.txt"):
    parts = line.split(None, 1)
    if not parts:
        continue
    total += 1
    ip = int(parts[0], 16)
    i = bisect.bisect_right(starts, ip) - 1
    if i >= 0 and ip < spans[i][1]:
        per_ip[ip] += 1
by_span = collections.Counter()
for ip, n in per_ip.items():
    by_span[bisect.bisect_right(starts, ip) - 1] += n
blob = open(capture + "/code.bin", "rb").read()
print("total samples %d, in generated code %d" % (total, sum(per_ip.values())))
for i, n in by_span.most_common(count):
    start, end, r, label = spans[i]
    print("== %s: %d samples, %d bytes" % (label, n, end - start))
    if r.get("offset") is None:
        print("   (no code)")
        continue
    code = blob[r["offset"] + start - r["start"]:r["offset"] + end - r["start"]]
    insns = g["disassemble"](code)
    hot = [k for k, (at, _, _) in enumerate(insns) if per_ip.get(start + at)]
    if not hot:
        continue
    lo, hi = max(0, hot[0] - 4), min(len(insns), hot[-1] + 5)
    for at, op, ops in insns[lo:hi]:
        s = per_ip.get(start + at, 0)
        print("%6s %5x  %-12s %s" % (s or "", at, op, ", ".join(ops)))
