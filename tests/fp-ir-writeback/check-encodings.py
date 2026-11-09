#!/usr/bin/env python3
"""Assemble FP IR fixtures independently and verify decoded effects and widths."""
import argparse
from pathlib import Path
import struct
import subprocess

ROOT = Path(__file__).resolve().parents[3]
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--output', type=Path, required=True)
a = p.parse_args()
a.output.mkdir(parents=True, exist_ok=True)
clang = ROOT / 'lineage-waydroid-23.2/prebuilts/clang/host/linux-x86/clang-r563880c/bin'
repo = ROOT / 'lineage-waydroid-23.2/frameworks/libs/binary_translation'
fixtures = []

def add(asm, rd, rn, bits, out=None, lanes=1, rg=False, wg=False, wv=True, wn=False):
    fixtures.append((asm, rd, rn, bits, out or bits, lanes, rg, wg, wv, wn))

for bits, scalar in [(32, 's'), (64, 'd')]:
    for rd, rn, rm in [(0, 1, 2), (31, 31, 31), (1, 1, 2)]:
        for op in ['fadd', 'fsub', 'fmul', 'fdiv', 'fnmul', 'fmax', 'fminnm']:
            add(f'{op} {scalar}{rd},{scalar}{rn},{scalar}{rm}', rd, rn, bits)
        for op in ['fmadd', 'fmsub', 'fnmadd', 'fnmsub']:
            add(f'{op} {scalar}{rd},{scalar}{rn},{scalar}{rm},{scalar}5', rd, rn, bits)
        for op in ['fabs', 'fneg', 'fsqrt', 'frintx', 'frinta', 'frintn']:
            add(f'{op} {scalar}{rd},{scalar}{rn}', rd, rn, bits)
        for ibits, gpr in [(32, 'w'), (64, 'x')]:
            for op in ['scvtf', 'ucvtf']:
                add(f'{op} {scalar}{rd},{gpr}{rn}', rd, rn, ibits, bits, rg=True)
                add(f'{op} {scalar}{rd},{gpr}{rn},#7', rd, rn, ibits, bits, rg=True)
            for op in ['fcvtzs', 'fcvtzu', 'fcvtas', 'fcvtns']:
                add(f'{op} {gpr}{rd},{scalar}{rn}', rd, rn, bits, ibits, wg=True, wv=False)
            add(f'fcvtzs {gpr}{rd},{scalar}{rn},#7', rd, rn, bits, ibits, wg=True, wv=False)
    for lanes in ([2, 4] if bits == 32 else [2]):
        for rd, rn, rm in [(0, 1, 2), (31, 31, 31)]:
            for op in ['fadd', 'fsub', 'fmul', 'fdiv', 'fmla', 'fmls', 'fmax', 'fminnm', 'fcmeq']:
                add(f'{op} v{rd}.{lanes}{scalar},v{rn}.{lanes}{scalar},v{rm}.{lanes}{scalar}',
                    rd, rn, bits, lanes=lanes)
            for op in ['fabs', 'fneg', 'fsqrt', 'frintx', 'scvtf', 'ucvtf', 'fcvtzs', 'fcvtau']:
                add(f'{op} v{rd}.{lanes}{scalar},v{rn}.{lanes}{scalar}', rd, rn, bits, lanes=lanes)
    add(f'fcmp {scalar}1,{scalar}2', 0, 1, bits, wv=False, wn=True)
    add(f'fcmp {scalar}1,#0.0', 8, 1, bits, wv=False, wn=True)
    add(f'fccmp {scalar}1,{scalar}2,#3,ne', 3, 1, bits, wv=False, wn=True)
add('fcvt d0,s1', 0, 1, 32, 64)
add('fcvt s0,d1', 0, 1, 64, 32)
asm=a.output/'fixtures.s';asm.write_text('.text\n'+'\n'.join(f[0] for f in fixtures)+'\n')
obj=a.output/'fixtures.o';binary=a.output/'fixtures.bin'
subprocess.run([clang/'clang','--target=aarch64-linux-gnu','-c',asm,'-o',obj],check=True)
subprocess.run([clang/'llvm-objcopy','-O','binary','--only-section=.text',obj,binary],check=True)
words=struct.unpack('<'+'I'*len(fixtures),binary.read_bytes())
checks=[]
for word,f in zip(words,fixtures):
    asm,rd,rn,bits,out,lanes,rg,wg,wv,wn=f
    checks.append(f'{{ auto n=DecodeFpIR(0x{word:08x}); if(!n) {{ fprintf(stderr,"{asm} rejected\\n"); return 1; }}')
    for field,val in [('dst',rd),('src',rn),('input_bits',bits),('output_bits',out),('lanes',lanes),
                      ('reads_gpr',rg),('writes_gpr',wg),('writes_vector',wv),('writes_nzcv',wn)]:
        checks.append(f'if(n->{field}!={int(val)}) {{ fprintf(stderr,"{asm}: {field}=%u expected={int(val)}\\n",unsigned(n->{field})); return 1; }}')
    checks.append('}')
probe=a.output/'probe.cc';probe.write_text('#include <cstdio>\n#include "berberis/lite_translator/arm64_fp_ir.h"\nusing namespace berberis::arm64;\nint main(){\n'+'\n'.join(checks)+'\n}\n')
subprocess.run(['c++','-std=c++20','-O2','-I',repo/'lite_translator/include','-I',repo/'decoder/include',probe,'-o',a.output/'probe'],check=True)
subprocess.run([a.output/'probe'],check=True)
print(f'{len(fixtures)} independent FP encodings passed')
