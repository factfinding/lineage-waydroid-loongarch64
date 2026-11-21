#!/usr/bin/env python3
"""On the device host as root, read-only: the JIT regions Berberis installed in
one profiled Genshin process (perf-PID.map, written while berberis.profiling
selects the package), by guest library and tier. Each line is
"HOST SIZE <last 16 chars of the guest path>_<tier>_0xGUEST+GUEST_SIZE".
With the host PID of a live process, guest addresses are resolved to full
paths through its /proc/PID/maps.
Usage: perfmap_by_library.py MAP [HOST_PID]"""
import bisect
import collections
import re
import sys

LINE = re.compile(r"^\S+ \S+ (.*)_(lite_la64(?:_prefix)?|hot_la64(?:_prefix)?|\w+?)_0x([0-9a-f]+)\+(\d+)$")

ranges = []
if len(sys.argv) > 2:
    for line in open("/proc/%s/maps" % sys.argv[2]):
        f = line.split(None, 5)
        if len(f) == 6 and "x" in f[1] and f[5].strip().startswith("/"):
            lo, hi = (int(x, 16) for x in f[0].split("-"))
            ranges.append((lo, hi, f[5].strip()))
    ranges.sort()
starts = [r[0] for r in ranges]


def library(guest, suffix):
    i = bisect.bisect_right(starts, guest) - 1
    if i >= 0 and ranges[i][0] <= guest < ranges[i][1]:
        path = ranges[i][2]
        for prefix in ("/data/app/", "/system/lib64/arm64/", "/system/"):
            if path.startswith(prefix):
                return path.split("/")[-1] + (" (system)" if prefix.startswith("/system") else "")
        return path
    return (suffix or "[anonymous]") + " (unresolved)"


regions = collections.Counter()
guest_bytes = collections.Counter()
unique = collections.defaultdict(set)
tiers = collections.Counter()
skipped = 0
for line in open(sys.argv[1], errors="replace"):
    m = LINE.match(line.rstrip())
    if not m:
        skipped += 1
        continue
    suffix, tier, guest, size = m.group(1), m.group(2), int(m.group(3), 16), int(m.group(4))
    tier = tier.replace("_prefix", "")
    tiers[tier] += 1
    lib = library(guest, suffix.strip())
    regions[(lib, tier)] += 1
    guest_bytes[(lib, tier)] += size
    unique[(lib, tier)].add(guest)

print("tiers:", dict(tiers), "unparsed lines:", skipped)
for tier in sorted(tiers):
    total = sum(n for (l, t), n in regions.items() if t == tier)
    print("\n== %s: %d regions" % (tier, total))
    rows = sorted(((n, l) for (l, t), n in regions.items() if t == tier), reverse=True)
    for n, lib in rows[:14]:
        print("%8d %5.1f%%  unique starts %7d  guest %6d KiB  %s" % (
            n, 100.0 * n / total, len(unique[(lib, tier)]), guest_bytes[(lib, tier)] >> 10, lib))
    rest = sum(n for n, l in rows[14:])
    if rest:
        print("%8d %5.1f%%  %d other libraries" % (rest, 100.0 * rest / total, len(rows) - 14))
