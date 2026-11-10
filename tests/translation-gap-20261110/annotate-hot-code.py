#!/usr/bin/env python3
"""Disassemble dumped Berberis regions and annotate per-instruction samples.
Usage: annotate-hot-code.py DUMPDIR [TOP_REGIONS] [--guest ELF]"""
import bisect, collections, json, re, subprocess, sys
from pathlib import Path
d = Path(sys.argv[1]); top = int(sys.argv[2]) if len(sys.argv) > 2 else 3
MC = '/home/noctis/aosp-la64/lineage-waydroid-23.2/prebuilts/clang/host/linux-x86/clang-r563880c/bin/llvm-mc'
meta = json.load(open(d / 'regions.json')); blob = (d / 'code.bin').read_bytes()
regions = sorted(meta['regions'], key=lambda r: r['start']); starts = [r['start'] for r in regions]
costs = []
for line in open(d / 'costs.map'):
    f = line.split()
    if len(f) == 4 and f[2] != 'skipped':
        costs.append((int(f[0], 16), int(f[0], 16) + int(f[1], 16), f[2]))
costs.sort(); cstarts = [c[0] for c in costs]
def cost_of(ip):
    i = bisect.bisect_right(cstarts, ip) - 1
    return costs[i][2] if i >= 0 and ip < costs[i][1] else '-'
samples = collections.Counter(); total = 0
for line in open(d / 'samples.txt'):
    f = line.split()
    if not f: continue
    try: ip = int(f[0], 16)
    except ValueError: continue
    total += 1; samples[ip] += 1
per_region = collections.Counter()
for ip, n in samples.items():
    i = bisect.bisect_right(starts, ip) - 1
    if i >= 0 and ip < regions[i]['start'] + regions[i]['size']:
        per_region[i] += n
print(f'total samples {total}; in dumped regions {sum(per_region.values())}')
for i, n in per_region.most_common(top):
    r = regions[i]
    print(f"\n##### region {r['name']} host {r['start']:#x}+{r['size']:#x}  samples {n} ({100*n/total:.1f}%)")
    code = blob[r['offset']:r['offset'] + r['size']]
    words = [code[k:k + 4] for k in range(0, len(code) - 3, 4)]
    def dis(ws):
        text = '\n'.join(' '.join(f'0x{b:02x}' for b in w) for w in ws)
        res = subprocess.run([MC, '--disassemble', '--triple=loongarch64'], input=text,
                             capture_output=True, text=True).stdout
        return [l.strip() for l in res.splitlines() if l.strip() and not l.strip().startswith('.text')]
    lines = dis(words)
    if len(lines) != len(words):
        lines = [(dis([w]) or ['<data>'])[0] for w in words]
    for k, insn in enumerate(lines):
        ip = r['start'] + 4 * k; n = samples.get(ip, 0)
        print(f"{n:6d} {cost_of(ip):34s} {ip:x}: {insn}")
