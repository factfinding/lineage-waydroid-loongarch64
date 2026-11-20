#!/usr/bin/env python3
"""Read-only: counts the translated regions of a Berberis perf map per guest
library (name suffix) and tier. Usage: map_libs.py PERF_MAP"""
import collections
import re
import sys

NAME = re.compile(r"^(.*)_(lite|hot|cached|preloaded)_la64(_prefix)?_0x[0-9a-f]+")
counts = collections.Counter()
for line in open(sys.argv[1], errors="replace"):
    p = line.split()
    if len(p) < 3:
        continue
    m = NAME.match(p[2])
    if m:
        counts[(m.group(1)[-24:], m.group(2))] += 1
    else:
        counts[(p[2][:24], "other")] += 1
total = collections.Counter()
for (lib, tier), n in counts.items():
    total[tier] += n
print("by tier:", dict(total))
for (lib, tier), n in counts.most_common(14):
    print(f"{n:8d}  {tier:9s}  {lib}")
