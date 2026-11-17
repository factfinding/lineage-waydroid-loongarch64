#!/usr/bin/env python3
"""Split a Geekbench perf capture into workloads and attribute each one.

Usage: gb-report.py DIR BERBERIS_UNSTRIPPED_SO GUEST_BASE_HEX RESULT_JSON
DIR holds samples.tsv.gz, artifacts.tsv and units-*.tsv from gb-extract.py.
Writes DIR/report.json and prints a text report.
"""
import bisect
import collections
import gzip
import json
import subprocess
import sys

d, bb_so, guest_base, result = sys.argv[1], sys.argv[2], int(sys.argv[3], 16), sys.argv[4]

# --- Berberis symbols (file offset -> vaddr -> symbol) ---
loads = []
for line in subprocess.run(['readelf', '-lW', bb_so], capture_output=True, text=True).stdout.splitlines():
    p = line.split()
    if p and p[0] == 'LOAD':
        loads.append((int(p[1], 16), int(p[2], 16), int(p[4], 16)))  # offset vaddr filesz
syms = []
for line in subprocess.run(['nm', '-n', '-S', '-C', '--defined-only', bb_so], capture_output=True,
                           text=True).stdout.splitlines():
    p = line.split(None, 3)
    if len(p) == 4 and p[2] in 'tTwW':
        syms.append((int(p[0], 16), int(p[1], 16), p[3]))
syms.sort()
sym_starts = [s[0] for s in syms]


def bb_symbol(off):
    for o, v, sz in loads:
        if o <= off < o + sz:
            va = off - o + v
            i = bisect.bisect_right(sym_starts, va) - 1
            if i >= 0 and va < syms[i][0] + max(syms[i][1], 1):
                name = syms[i][2]
                return name if len(name) < 110 else name[:107] + '...'
            return f'?{va:x}'
    return f'?off{off:x}'


tags = dict(line.split('\t') for line in open(f'{d}/artifacts.tsv').read().splitlines())
units = {}
for tag in tags:
    units[tag] = [tuple(l.split('\t')) for l in open(f'{d}/units-{tag}.tsv').read().splitlines()]

# --- read samples ---
samples = []
with gzip.open(f'{d}/samples.tsv.gz', 'rt') as f:
    for line in f:
        t, tid, cat, key = line.rstrip('\n').split('\t', 3)
        samples.append((float(t), int(tid), cat, key))
samples.sort()
t0 = samples[0][0]

# --- segmentation by idle gaps ---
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
# merge segments separated by gaps shorter than 3 s
merged = []
for s in segs:
    if merged and s[0] - merged[-1][1] < 3:
        merged[-1][1] = s[1]
    else:
        merged.append(s)
merged = [s for s in merged if s[1] - s[0] >= 2]

doc = json.load(open(result))
names = []
for sec in doc['sections']:
    for w in sec['workloads']:
        names.append((sec['name'], w['name'], w.get('runtime_warmup', 0) + sum(w.get('runtimes', []))))
print(f'{len(merged)} busy segments, {len(names)} workloads in the result')


def guest_of(cat, key):
    if cat == 'aot':
        tag, idx, off = key.split(':')
        if idx == '?':
            return f'{tag}:?'
        u = units[tag][int(idx)]
        return f'{tags[tag].rsplit("/", 1)[-1][:6]}:{u[1]}'
    if cat == 'jit':
        g = key.split(':')[0]
        try:
            a = int(g, 16)
        except ValueError:
            return 'jit:?'
        rel = a - guest_base
        return f'gb:{rel:x}' if 0 <= rel < 0x10000000 else f'jit:{g}'
    return None


report = []
offset = 0
while len(merged) > len(names) and merged[-1][1] - merged[-1][0] < 6:
    merged.pop()  # trailing result-saving activity
for k, (a, b) in enumerate(merged):
    label = names[k - offset] if 0 <= k - offset < len(names) else ('?', f'segment{k}', 0)
    lo, hi = t0 + a, t0 + b
    ss = [s for s in samples[bisect.bisect_left(samples, (lo,)):bisect.bisect_left(samples, (hi,))]]
    n = len(ss)
    cats = collections.Counter(s[2] for s in ss)
    bb = collections.Counter()
    lib = collections.Counter()
    kern = collections.Counter()
    guest = collections.Counter()
    for _, _, cat, key in ss:
        if cat == 'bb':
            bb[bb_symbol(int(key, 16))] += 1
        elif cat == 'lib':
            lib[key] += 1
        elif cat == 'kernel':
            kern[key] += 1
        elif cat in ('aot', 'jit'):
            g = guest_of(cat, key)
            guest[(cat, g)] += 1
    threads = collections.Counter(s[1] for s in ss)
    if label[0] == "Single-Core" and threads:
        main_tid, main_n = threads.most_common(1)[0]
        mc = collections.Counter(s[2] for s in ss if s[1] == main_tid)
        mbb = collections.Counter(bb_symbol(int(s[3], 16)) for s in ss if s[1] == main_tid and s[2] == "bb")
        mlib = collections.Counter(s[3] for s in ss if s[1] == main_tid and s[2] == "lib")
        print(f"   MAIN tid {main_tid}: {main_n/n:.0%} of samples; " + "  ".join(f"{c} {v/main_n:.1%}" for c, v in mc.most_common()))
        for sname, v in mbb.most_common(5): print(f"      bb  {v/main_n:6.1%}  {sname}")
        for sname, v in mlib.most_common(3): print(f"      lib {v/main_n:6.1%}  {sname}")
    entry = {
        'section': label[0], 'workload': label[1], 'result_seconds': label[2],
        'seconds': b - a, 'samples': n, 'threads': len(threads),
        'categories': {c: round(v / n, 4) for c, v in cats.most_common()},
        'berberis': [(s, round(v / n, 4)) for s, v in bb.most_common(12)],
        'libs': [(s, round(v / n, 4)) for s, v in lib.most_common(6)],
        'kernel': [(s, round(v / n, 4)) for s, v in kern.most_common(4)],
        'guest': [(f'{c}:{g}', round(v / n, 4)) for (c, g), v in guest.most_common(12)],
    }
    report.append(entry)
    print(f"\n== {label[0]} / {label[1]}: {b - a}s (result {label[2]:.0f}s), {n} samples, {len(threads)} threads")
    print('   ' + '  '.join(f'{c} {v:.1%}' for c, v in entry['categories'].items()))
    for s, v in entry['berberis'][:8]:
        print(f'   bb   {v:6.1%}  {s}')
    for s, v in entry['libs'][:3]:
        print(f'   lib  {v:6.1%}  {s}')
    for s, v in entry['kernel'][:2]:
        print(f'   kern {v:6.1%}  {s}')
    for s, v in entry['guest'][:6]:
        print(f'   code {v:6.1%}  {s}')
json.dump(report, open(f'{d}/report.json', 'w'), indent=1)
