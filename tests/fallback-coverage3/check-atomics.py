#!/usr/bin/env python3
"""Independently validate all bitwise LSE words used by the device tests."""
import argparse
from pathlib import Path
import struct
import subprocess
import json
p = argparse.ArgumentParser()
p.add_argument('--work', type=Path, required=True)
p.add_argument('--gnu-prefix', default='aarch64-linux-gnu-')
a = p.parse_args()
a.work.mkdir(parents=True, exist_ok=True)
words, lines = [], []
for op, name in enumerate(['ldclr', 'ldeor', 'ldset'], 1):
    for size in range(4):
        for order in range(4):
            for alias in range(5):
                rs = 31 if alias == 3 else 0
                rt = 0 if alias == 1 else 2 if alias == 2 else 31 if alias == 4 else 1
                reg = 'x' if size == 3 else 'w'
                src = reg + ('zr' if rs == 31 else str(rs))
                dst = reg + ('zr' if rt == 31 else str(rt))
                mnemonic = name + ['', 'l', 'a', 'al'][order] + ['b','h','',''][size]
                lines.append(f'{mnemonic} {src}, {dst}, [x2]')
                words.append(0x38200000 | size << 30 | order << 22 | rs << 16 | op << 12 | 2 << 5 | rt)
(a.work/'words.s').write_text('.arch armv8.1-a\n.text\n'+'\n'.join(lines)+'\n')
for name,cmd in [('gnu',[a.gnu_prefix+'as']),('llvm',['llvm-mc-20','--triple=aarch64','--mattr=+lse','--filetype=obj'])]:
    subprocess.run([*cmd,str(a.work/'words.s'),'-o',str(a.work/(name+'.o'))],check=True)
    subprocess.run(['llvm-objcopy-20','--only-section=.text','-O','binary',str(a.work/(name+'.o')),str(a.work/(name+'.bin'))],check=True)
    actual=(a.work/(name+'.bin')).read_bytes()
    assert actual == struct.pack('<'+'I'*len(words),*words)
(a.work/'report.json').write_text(json.dumps(dict(encodings=len(words),gnu_llvm_agree=True),indent=2)+'\n')
print(f'{len(words)} GNU/LLVM atomic encodings match device cases')
