"""Difference of two berberis-aot summary pairs (lookups + mutex held lines):
the lookups of one phase. usage: aot_segment.py START END (files holding the
two summary lines at the start and at the end of the phase)."""
import re
import sys


def parse(path):
    text = open(path, encoding="utf-8").read()
    t = re.findall(r"^\S+ (\S+) .*berberis-aot: lookups", text, re.M)[-1]
    look = re.search(r"lookups hit (\d+), waited (\d+) \((\d+) us\); missed: (.*)$", text, re.M)
    held = re.search(r"mutex held (\d+) us, (.*); unit source checks (\d+) \((\d+) KiB\)", text)
    counts = {"hit": int(look.group(1))}
    for item in look.group(4).split(", "):
        k, v = item.rsplit(" ", 1)
        counts[k] = int(v)
    hold = {}
    for item in held.group(2).split(", "):
        k, v = item.rsplit(" ", 1)
        hold[k] = int(v)
    return t, counts, hold, int(look.group(2)), int(look.group(3)), int(held.group(1)), int(held.group(3)), int(held.group(4))


a, b = parse(sys.argv[1]), parse(sys.argv[2])
print("phase %s -> %s" % (a[0], b[0]))
lookups = 0
for k in sorted(set(a[1]) | set(b[1]) | set(b[2]), key=lambda k: -(b[2].get(k, 0) - a[2].get(k, 0))):
    n = b[1].get(k, 0) - a[1].get(k, 0)
    us = b[2].get(k, 0) - a[2].get(k, 0)
    if k not in ("busy", "fork"):
        lookups += n
    if n or us:
        print("  %-22s %7d lookups  held %8.3f s  %6.1f us each" % (k, n, us / 1e6, us / n if n else 0))
print("  lookups %d, held %.3f s (%.1f us each); waits %d, %.3f s; unit source checks %d (%.1f MB)" % (
    lookups, (b[5] - a[5]) / 1e6, (b[5] - a[5]) / lookups, b[3] - a[3], (b[4] - a[4]) / 1e6,
    b[6] - a[6], (b[7] - a[7]) / 1024))
