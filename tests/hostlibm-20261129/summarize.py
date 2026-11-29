#!/usr/bin/env python3
"""Summarizes hostlibm-round.sh's perf-stat.txt: medians over repetitions.
insnmix: scale 3 minus scale 1 (two scales of the kernel alone), per
iteration for libm and libc_memcpy; bullet and scimark: whole runs."""
import collections
import re
import statistics
import sys

ITERATIONS = {"libm": 5e6, "libc_memcpy": 10e6}
insnmix = collections.defaultdict(lambda: collections.defaultdict(dict))
kernels = collections.defaultdict(list)
for line in open(sys.argv[1]):
    m = re.match(r"insnmix (\S+) on=(\d) scale=(\d) rep=(\d+) (.*)", line)
    if m:
        values = dict(kv.split("=") for kv in m.group(5).split())
        insnmix[(m.group(1), m.group(2))][m.group(4)][m.group(3)] = {
            k: float(v) for k, v in values.items()}
        continue
    m = re.match(r"kernel (\S+) on=(\d) rep=\d+ (.*)", line)
    if m:
        values = dict(kv.split("=") for kv in m.group(3).split())
        kernels[(m.group(1), m.group(2))].append({k: float(v) for k, v in values.items()})


def median_delta(reps, key):
    return statistics.median(r["3"][key] - r["1"][key] for r in reps.values() if "1" in r and "3" in r)


cases = sorted({c for c, _ in insnmix})
for case in cases:
    row = []
    for on in "01":
        reps = insnmix.get((case, on))
        if not reps:
            continue
        cycles = median_delta(reps, "cycles")
        instructions = median_delta(reps, "instructions")
        if case in ITERATIONS:
            n = 2 * 3 * ITERATIONS[case]
            row.append("on=%s %7.1f cycles/iter %7.1f insns/iter" % (on, cycles / n, instructions / n))
        else:
            row.append("on=%s %.3fG cycles %.3fG insns" % (on, cycles / 1e9, instructions / 1e9))
    if len(row) == 2:
        off = median_delta(insnmix[(case, "0")], "cycles")
        on = median_delta(insnmix[(case, "1")], "cycles")
        row.append("ratio %.3f" % (on / off))
    print("insnmix %-12s %s" % (case, "  ".join(row)))
for name in sorted({k for k, _ in kernels}):
    off = kernels.get((name, "0"), [])
    on = kernels.get((name, "1"), [])
    if not off or not on:
        continue
    c0 = statistics.median(r["cycles"] for r in off)
    c1 = statistics.median(r["cycles"] for r in on)
    print("kernel  %-18s off %.3fG cycles  on %.3fG cycles  ratio %.3f  (%d reps)" % (
        name, c0 / 1e9, c1 / 1e9, c1 / c0, min(len(off), len(on))))
