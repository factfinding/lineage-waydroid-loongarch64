#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Attribute perf samples of one translated process to generated-code costs.

Inputs come from a single run with BERBERIS_COST_MAP=1 and BERBERIS_PROFILING=1:
  --samples   text from `perf script -F ip,dso,sym` (one sample per line)
  --cost-map  /data/local/tmp/berberis-costs-PID.map (start size area/cost guest_pc)
  --perf-map  /data/local/tmp/perf-PID.map (start size name), region granularity

Each sample is classified, in order, as a costed generated-code range, a
generated region without cost ranges, a shared FP helper, or a regular DSO
(translation runtime symbol, host library, kernel). Percentages are shares of
this process's samples, not instruction counts.
"""
import argparse
import bisect
import collections
import json
from pathlib import Path
import re


class Ranges:
    def __init__(self):
        self.items = []

    def add(self, start, size, value):
        self.items.append((start, start + size, value))

    def freeze(self):
        self.items.sort()
        self.starts = [s for s, _, _ in self.items]

    def find(self, ip):
        i = bisect.bisect_right(self.starts, ip) - 1
        if i >= 0 and ip < self.items[i][1]:
            return self.items[i][2]
        return None


def read_cost_map(path):
    costs, skipped = Ranges(), Ranges()
    for line in path.read_text().splitlines():
        fields = line.split()
        if len(fields) != 4:
            continue
        start, size = int(fields[0], 16), int(fields[1], 16)
        if fields[2] == 'skipped':
            skipped.add(start, size, fields[3])
        else:
            area, _, kind = fields[2].partition('/')
            costs.add(start, size, (area, kind))
    costs.freeze()
    skipped.freeze()
    return costs, skipped


def read_perf_map(path):
    regions = Ranges()
    for line in path.read_text().splitlines():
        fields = line.split(maxsplit=2)
        if len(fields) == 3:
            regions.add(int(fields[0], 16), int(fields[1], 16), fields[2])
    regions.freeze()
    return regions


def module_of(region_name):
    # ProfilerLogGeneratedCode names: <last 16 chars of guest path>_<suffix>_0xPC+N
    if region_name.startswith('shared_fp_helper') or 'shared_fp_helper' in region_name:
        return 'shared_fp_helper'
    head = region_name.split('_lite_la64')[0].split('_hot_la64')[0].split('_cached_la64')[0]
    return head.rstrip('_') or '?'


def classify_dso(dso, sym):
    d = dso.strip('()')
    if 'kernel' in d or d.startswith('[k') or d == 'kernel':
        return 'kernel'
    if d.endswith('libberberis_arm64.so'):
        s = sym or '?'
        if 'Interpret' in s or 'interpreter' in s.lower():
            return 'runtime:interpreter'
        if 'Translat' in s or 'Lite' in s or 'Emit' in s or 'Alloc' in s or 'opt::' in s:
            return 'runtime:compiler'
        if 'entry' in s or 'Dispatch' in s or 'HostCall' in s or 'Wrapped' in s:
            return 'runtime:dispatch/host-call'
        return 'runtime:other'
    if '/arm64/' in d:
        return 'guest-dso-unexpected'
    if d.endswith(('libc.so', 'libm.so', 'libdl.so', 'linker64')):
        return 'host:' + d.rsplit('/', 1)[-1]
    if d in ('[unknown]', 'unknown', ''):
        return 'unknown'
    return 'host:other'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--samples', type=Path, required=True)
    ap.add_argument('--cost-map', type=Path, required=True)
    ap.add_argument('--perf-map', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    ap.add_argument('--window', type=float, default=0,
                    help='keep only samples in the final WINDOW seconds (steady state)')
    args = ap.parse_args()
    costs, skipped = read_cost_map(args.cost_map)
    regions = read_perf_map(args.perf_map)

    category = collections.Counter()
    cost = collections.Counter()
    area = collections.Counter()
    modules = collections.Counter()
    runtime_syms = collections.Counter()
    hot_regions = collections.Counter()
    total = 0
    lines = args.samples.read_text(errors='replace').splitlines()
    # perf script -F time,ip,sym,dso: "<time>: <ip> <symbol> (<dso>)"
    timed = []
    for line in lines:
        head, sep, tail = line.partition(':')
        try:
            timed.append((float(head), tail) if sep else (None, line))
        except ValueError:
            timed.append((None, line))
    times = [t for t, _ in timed if t is not None]
    if args.window and times:
        end = max(times)
        timed = [(t, l) for t, l in timed if t is not None and t >= end - args.window]
    for _, line in timed:
        fields = line.split(None, 1)
        if not fields:
            continue
        try:
            ip = int(fields[0], 16)
        except ValueError:
            continue
        if ip >= 0x9000000000000000:
            total += 1
            category['kernel'] += 1
            continue
        rest = fields[1] if len(fields) > 1 else ''
        match = re.search(r'\(([^()]*)\)\s*$', rest)
        dso = match.group(1) if match else ''
        sym = rest[:match.start()].strip() if match else rest.strip()
        total += 1
        region = regions.find(ip)
        c = costs.find(ip)
        if c is not None:
            a, k = c
            category['generated'] += 1
            cost[k] += 1
            area[a] += 1
            cost[a + '/' + k] += 1
        elif region is not None and module_of(region) == 'shared_fp_helper':
            category['generated'] += 1
            cost['shared_fp_helper'] += 1
            area['shared_fp_helper'] += 1
        elif region is not None:
            category['generated'] += 1
            label = 'skipped_shape' if skipped.find(ip) else 'uncosted'
            cost[label] += 1
            area[label] += 1
        else:
            k = classify_dso(dso, sym)
            category[k] += 1
            if k.startswith('runtime'):
                runtime_syms[sym or '?'] += 1
        if region is not None:
            modules[module_of(region)] += 1
            hot_regions[region] += 1

    def pct(counter):
        return {k: {'samples': v, 'percent': round(100.0 * v / total, 2)}
                for k, v in counter.most_common()}
    result = {
        'total_samples': total,
        'category': pct(category),
        'generated_area': pct(area),
        'generated_cost': pct(cost),
        'guest_module': pct(modules),
        'runtime_symbols': pct(collections.Counter(dict(runtime_syms.most_common(25)))),
        'hot_regions': pct(collections.Counter(dict(hot_regions.most_common(20)))),
    }
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({k: result[k] for k in ['total_samples', 'category', 'generated_area']},
                     indent=2))


if __name__ == '__main__':
    main()
