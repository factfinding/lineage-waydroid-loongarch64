#!/usr/bin/env python3
"""Share of Geekbench samples (2026-11-16 profile) in JIT regions / AOT units
whose guest range contains FP conversion or rounding forms that still take
the exact path. Each family is counted independently. Run from
logs/gb7-20261116 (needs gb-all.s and prof/)."""
import bisect
import collections
import gzip
import json
import re

D = "prof"
BASE = 0x7ffc2195a000

families = {
    "frint": re.compile(r"\tfrint[npmzaxi]\t"),
    "fcvtl/n": re.compile(r"\tfcvt(l2?|n2?|xn)\t"),
    "fixed": re.compile(r"\t(fcvtz[su]|[su]cvtf)\t[^\n]*#"),
    "away/uround": re.compile(r"\t(fcvta[su]|fcvt[npm]u)\t"),
    "ucvtf-x": re.compile(r"\tucvtf\t[sd]\d+, x"),
    "fp16cvt": re.compile(r"\tfcvt\t(h\d+|[sd]\d+, h)"),
}
addr = re.compile(r"^ *([0-9a-f]+):")
pcs = {k: [] for k in families}
with open("gb-all.s", errors="replace") as f:
    for line in f:
        if "cvt" not in line and "frint" not in line:
            continue
        m = addr.match(line)
        if not m:
            continue
        for k, r in families.items():
            if r.search(line):
                pcs[k].append(int(m.group(1), 16))
for v in pcs.values():
    v.sort()
print({k: len(v) for k, v in pcs.items()})


def contains(v, lo, hi):
    i = bisect.bisect_left(v, lo)
    return i < len(v) and v[i] < hi


jit = {}
for line in open(f"{D}/perf.map"):
    p = line.split()
    if len(p) == 3 and "_0x" in p[2]:
        start, size = p[2].rsplit("_0x", 1)[1].split("+")
        jit[start] = int(size)
units = {}
for line in open(f"{D}/units-a0.tsv"):
    i, vaddr, gsize, _, _ = line.split("\t")
    units[i] = (int(vaddr, 16), int(gsize))

report = json.load(open(f"{D}/report.json"))
samples = []
with gzip.open(f"{D}/samples.tsv.gz", "rt") as f:
    for line in f:
        t, tid, cat, key = line.rstrip("\n").split("\t", 3)
        samples.append((float(t), cat, key))
samples.sort()
t0 = samples[0][0]
per_sec = collections.Counter(int(s[0] - t0) for s in samples)
end = int(samples[-1][0] - t0) + 1
busy = [per_sec.get(i, 0) > 300 for i in range(end)]
segs, i = [], 0
while i < end:
    if busy[i]:
        j = i
        while j < end and busy[j]:
            j += 1
        segs.append([i, j])
        i = j
    else:
        i += 1
merged = []
for s in segs:
    if merged and s[0] - merged[-1][1] < 3:
        merged[-1][1] = s[1]
    else:
        merged.append(s)
merged = [s for s in merged if s[1] - s[0] >= 2][:len(report)]

print("%-6s %-22s" % ("", "workload") + "".join("%12s" % k for k in pcs))
for (a, b), entry in zip(merged, report):
    lo = bisect.bisect_left(samples, (t0 + a,))
    hi = bisect.bisect_left(samples, (t0 + b,))
    n = hi - lo
    hits = collections.Counter()
    for t, cat, key in samples[lo:hi]:
        rng = None
        if cat == "jit":
            g = key.split(":")[0]
            try:
                rel = int(g, 16) - BASE
            except ValueError:
                continue
            rng = (rel, rel + jit.get(g, 0))
        elif cat == "aot" and key.startswith("a0:") and key.split(":")[1] != "?":
            u = units.get(key.split(":")[1])
            if u:
                rng = (u[0], u[0] + u[1])
        if rng:
            for k, v in pcs.items():
                if contains(v, *rng):
                    hits[k] += 1
    print("%-6s %-22s" % (entry["section"][:6], entry["workload"][:22]) +
          "".join("%11.2f%%" % (100.0 * hits[k] / n) for k in pcs))
