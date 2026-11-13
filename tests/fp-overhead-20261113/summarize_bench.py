#!/usr/bin/env python3
"""Summarize run-native-translation-bench.py results against a base variant.
Usage: summarize_bench.py OUTPUT_DIR [BASE_VARIANT]
Prints, per case: base slowdown vs native, then each other translated
variant's warm-time ratio to the base (and host instruction ratio when perf
stat was collected), followed by geometric means and min/max ratios."""
import json
import math
import sys
from pathlib import Path

out = Path(sys.argv[1])
base = sys.argv[2] if len(sys.argv) > 2 else 'cur'
summary = json.loads((out / 'summary.json').read_text())
meta = json.loads((out / 'metadata.json').read_text())
variants = [v for v in meta['variants'] if v not in ('native', base)]
print(f"{out.name}: rounds={meta['rounds']} base={base} library={meta['library_sha256'][:16]}")
print(f"{'case':24s} {'native s':>9s} {base + ' x':>8s} " +
      ' '.join(f'{v:>15s}' for v in variants))
ratios = {v: [] for v in variants}
for case, values in summary.items():
    if base not in values or 'native' not in values:
        continue
    reference = values[base]
    cells = []
    for v in variants:
        if v not in values:
            cells.append(f"{'-':>15s}")
            continue
        r = values[v]['warm_seconds'] / reference['warm_seconds']
        ratios[v].append(r)
        insns = ''
        if 'instructions' in values[v] and 'instructions' in reference:
            insns = f" i{values[v]['instructions'] / reference['instructions']:.2f}"
        cells.append(f'{r:9.3f}{insns:>6s}')
    print(f"{case:24s} {values['native']['warm_seconds']:9.4f} "
          f"{reference['slowdown']:8.2f} " + ' '.join(cells))
for v, rs in ratios.items():
    if rs:
        geo = math.exp(sum(map(math.log, rs)) / len(rs))
        print(f'{v:8s} geomean {geo:.3f}  min {min(rs):.3f}  max {max(rs):.3f}  cases {len(rs)}')
