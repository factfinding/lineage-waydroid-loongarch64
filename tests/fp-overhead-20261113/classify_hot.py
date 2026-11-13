#!/usr/bin/env python3
"""Classify annotated hot-region instructions into overhead categories.
Usage: classify_hot.py DUMPROOT [kernel ...]
Reads DUMPROOT/<kernel>/annotated.txt (annotate-hot-code.py output) and prints,
per kernel, the share of region samples per category over the dumped top
regions. Sample skid on an out-of-order core blurs single instructions, so
read the categories as approximate shares, not exact cycle costs."""
import collections
import re
import sys
from pathlib import Path

LINE = re.compile(r'^\s*(\d+)\s+\S+\s+([0-9a-f]+):\s+(\S+)\s*(.*)$')


def classify(insns):
    """insns: list of (samples, mnemonic, operands); returns category per index."""
    cats = ['other'] * len(insns)
    for i, (_, m, ops) in enumerate(insns):
        nxt = insns[i + 1] if i + 1 < len(insns) else (0, '', '')
        nxt2 = insns[i + 2] if i + 2 < len(insns) else (0, '', '')
        if m == 'rotri.w' and ops.endswith(', 24') and nxt[1] == 'andi' and nxt[2].endswith('1795'):
            cats[i] = cats[i + 1] = 'fpcr-check'
            if nxt2[1] == 'bnez':
                cats[i + 2] = 'fpcr-check'
        elif m == 'movfr2gr.d' and nxt[1] == 'bstrpick.d' and nxt[2].endswith('31, 0') \
                and nxt2[1] == 'vxor.v':
            for k in range(4):
                if i + k < len(insns):
                    cats[i + k] = 'fp-zero-single'
        elif cats[i] != 'other':
            continue
        elif m == 'vinsgr2vr.d' and ops.endswith('$zero, 1'):
            cats[i] = 'fp-zero-double'
        elif m == 'vor.v' and len(set(o.strip() for o in ops.split(',')[1:])) == 1:
            cats[i] = 'vector-copy'
        elif m in ('vxor.v',) and len(set(o.strip() for o in ops.split(','))) == 1:
            cats[i] = 'fp-load-or-zero'
        elif m.startswith(('x86', 'arm')) or m in ('setarmj', 'setx86j'):
            cats[i] = 'flags-lbt'
        elif m == 'bstrpick.d' and ops.endswith('55, 0'):
            cats[i] = 'address-tbi'
        elif m == 'ld.bu' and '$s8, 864' in ops:
            cats[i] = 'signal-poll'
        elif m.startswith(('fadd', 'fsub', 'fmul', 'fdiv', 'fsqrt', 'fmadd', 'fmsub', 'fnmadd',
                           'fnmsub', 'fmax', 'fmin', 'fabs', 'fneg', 'vfadd', 'vfsub', 'vfmul',
                           'vfdiv', 'vfsqrt', 'vfmadd', 'vfmsub', 'vfnmadd', 'vfnmsub', 'vfmax',
                           'vfmin', 'fcmp', 'vfcmp', 'ftint', 'ffint', 'vftint', 'vffint',
                           'fcvt', 'vfcvt')):
            cats[i] = 'fp-arith'
        elif m.startswith(('ld.', 'ldx.', 'fld', 'vld', 'ldptr')):
            cats[i] = 'load'
        elif m.startswith(('st.', 'stx.', 'fst', 'vst', 'stptr')):
            cats[i] = 'store'
        elif m.startswith(('b', 'j')) and m not in ('bstrpick.d', 'bstrpick.w', 'bstrins.d',
                                                  'bstrins.w', 'bitrev.w', 'bitrev.d',
                                                  'bytepick.d', 'bytepick.w'):
            cats[i] = 'branch'
        elif m in ('movfcsr2gr', 'movgr2fcsr'):
            cats[i] = 'fcsr'
        elif m.startswith('movfr2gr') or m.startswith('movgr2fr') or m.startswith('vinsgr2vr') \
                or m.startswith('vpickve2gr') or m.startswith('movcf2gr'):
            cats[i] = 'gpr-fpr-transfer'
    return cats


def main():
    root = Path(sys.argv[1])
    kernels = sys.argv[2:] or sorted(p.name for p in root.iterdir() if (p / 'annotated.txt').exists())
    order = ['fp-arith', 'fpcr-check', 'fp-zero-single', 'fp-zero-double', 'vector-copy',
             'fp-load-or-zero', 'gpr-fpr-transfer', 'fcsr', 'flags-lbt', 'address-tbi', 'load',
             'store', 'branch', 'signal-poll', 'other']
    print(f"{'kernel':24s} {'regions%':>8s} " + ' '.join(f'{c[:12]:>12s}' for c in order))
    for kernel in kernels:
        text = (root / kernel / 'annotated.txt').read_text().splitlines()
        regions, current, covered = [], None, 0.0
        for line in text:
            if line.startswith('#####'):
                current = []
                regions.append(current)
                covered += float(re.search(r'\(([\d.]+)%\)', line).group(1))
            elif current is not None:
                m = LINE.match(line)
                if m:
                    current.append((int(m[1]), m[3], m[4]))
        totals = collections.Counter()
        for insns in regions:
            for (samples, _, _), cat in zip(insns, classify(insns)):
                totals[cat] += samples
        total = sum(totals.values()) or 1
        print(f'{kernel:24s} {covered:8.1f} ' +
              ' '.join(f'{100 * totals[c] / total:12.1f}' for c in order))


if __name__ == '__main__':
    main()
