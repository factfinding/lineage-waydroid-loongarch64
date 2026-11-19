#!/usr/bin/env python3
"""Summarizes second-tier P0 compile statistics from a logcat capture
(`logcat -v threadtime | grep compile-...`). Each thread prints cumulative
totals per tier at power-of-two counts; the last line of each thread and
tier is taken and summed per process. Usage: p0app_report.py LOG [PID=NAME...]"""
import collections
import re
import sys

LINE = re.compile(r"^\S+ \S+\s+(\d+)\s+(\d+) \S \S+\s*: berberis-la64: (compile-stats|compile-hist) (.*)$")
FIELD = re.compile(r"(\w+)=(\S+)")
BUCKETS = ["le64", "le128", "le256", "le512", "le1k", "gt1k"]

names = dict(arg.split("=", 1) for arg in sys.argv[2:])
last = {}
for line in open(sys.argv[1], errors="replace"):
    m = LINE.match(line)
    if not m:
        continue
    pid, tid, kind, rest = m.groups()
    fields = dict(FIELD.findall(rest))
    last[(pid, tid, kind, fields.get("tier"))] = fields

stats = collections.defaultdict(lambda: collections.Counter())
hist = collections.defaultdict(lambda: {b: [0, 0, 0] for b in BUCKETS})
pools = {}
threads = collections.defaultdict(set)
for (pid, tid, kind, tier), f in last.items():
    threads[pid].add(tid)
    if kind == "compile-stats":
        for k, v in f.items():
            if k != "tier" and v.isdigit():
                stats[(pid, tier)][k] += int(v)
    else:
        for b in BUCKETS:
            count, avg_us, max_us = (int(x) for x in f[b].split("/"))
            h = hist[(pid, tier)][b]
            h[0] += count
            h[1] += count * avg_us
            h[2] = max(h[2], max_us)
        for k in ("cache_hits", "aot_hits"):
            stats[(pid, tier)][k] += int(f[k])
        # Process-wide values: keep the largest snapshot.
        cur = pools.get(pid, {})
        for k in ("pool_bytes", "cold_pool_bytes", "superseded_bytes", "invalidated_bytes"):
            cur[k] = max(cur.get(k, 0), int(f[k]))
        pools[pid] = cur

for pid in sorted(threads, key=int):
    print(f"== pid {pid} {names.get(pid, '')}: {len(threads[pid])} threads reporting")
    p = pools.get(pid, {})
    if p:
        pool = p["pool_bytes"] + p["cold_pool_bytes"]
        dead = p["superseded_bytes"] + p["invalidated_bytes"]
        print(f"  code pool {pool / 2**20:.1f} MiB; superseded {p['superseded_bytes'] / 2**20:.1f} MiB, "
              f"invalidated {p['invalidated_bytes'] / 2**20:.1f} MiB ({dead / max(pool, 1):.1%} of pool)")
    for tier in ("1", "2"):
        s = stats.get((pid, tier))
        if not s:
            continue
        label = "first gear" if tier == "1" else "gear-up"
        total_ms = s["total_ns"] / 1e6
        print(f"  {label}: attempts {s['attempts']} installs {s['installs']} "
              f"cache_hits {s['cache_hits']} aot_hits {s['aot_hits']} total {total_ms:.0f} ms "
              f"(lookup {s['lookup_ns'] / 1e6:.0f}, decode {s['decode_ns'] / 1e6:.0f}, "
              f"allocate {s['optimize_ns'] / 1e6:.0f}, emit {s['emit_ns'] / 1e6:.0f}, "
              f"install {s['install_ns'] / 1e6:.0f}) spills {s['unified_spills']}")
        h = hist.get((pid, tier))
        if h:
            cells = []
            for b in BUCKETS:
                count, sum_us, max_us = h[b]
                if count:
                    cells.append(f"{b} {count}x avg {sum_us / count / 1000:.2f} ms max {max_us / 1000:.1f} ms")
            print("    compiled by guest size: " + "; ".join(cells))
