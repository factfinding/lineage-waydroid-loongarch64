#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Check scalar FMA decoding independently with GNU/LLVM and AArch64 QEMU.

This isolates decoding/register-cache regressions using exact, finite arithmetic.
It does not claim coverage of exceptional FP values or non-default FPCR modes.
"""

import argparse
import json
import struct
import subprocess
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--work', type=Path, required=True)
p.add_argument('--output', type=Path, required=True)
p.add_argument('--observed', type=Path, required=True)
p.add_argument('--gnu-prefix', default='aarch64-linux-gnu-')
p.add_argument('--qemu', default='qemu-aarch64')
p.add_argument('--clang', default='clang')
a = p.parse_args()
a.work.mkdir(parents=True, exist_ok=True)


def run(args):
    return subprocess.run(list(map(str, args)), check=True, capture_output=True).stdout


entries = []
for width, suffix in enumerate(('s', 'd')):
    for opindex, op in enumerate(('fmadd', 'fmsub', 'fnmadd', 'fnmsub')):
        for ra in range(32):
            rn, rm, rd = (ra + 3) % 32, (ra + 11) % 32, (ra + 19) % 32
            aliases = [(rd, rn, rm), (rn, rn, rm), (rm, rn, rm),
                       (ra, rn, rm), (rd, rn, rn), (rd, ra, rm), (ra, ra, ra)]
            for d, n, m in aliases:
                word = (0x1f000000 | width << 22 | (opindex >> 1) << 21 |
                        (opindex & 1) << 15 | m << 16 | ra << 10 | n << 5 | d)
                asm = f'{op} {suffix}{d},{suffix}{n},{suffix}{m},{suffix}{ra}'
                entries.append((width * 4 + opindex, word, asm))
observed = json.loads(a.observed.read_text())['instructions']
for row in observed:
    if row['assembly'].startswith('fmadd'):
        entries.append((8, int(row['opcode'], 16), row['assembly']))
assert sum(group == 8 for group, _, _ in entries) == 71
assembly = '.text\n' + '\n'.join(asm for _, _, asm in entries) + '\n'
(a.work / 'instructions.s').write_text(assembly)
run([a.gnu_prefix + 'as', a.work / 'instructions.s', '-o', a.work / 'gnu.o'])
run(['llvm-mc-20', '--triple=aarch64', '--filetype=obj',
     a.work / 'instructions.s', '-o', a.work / 'llvm.o'])
for kind in ('gnu', 'llvm'):
    run([a.gnu_prefix + 'objcopy', '-O', 'binary', '--only-section=.text',
         a.work / (kind + '.o'), a.work / (kind + '.bin')])
expected = b''.join(struct.pack('<I', word) for _, word, _ in entries)
assert (a.work / 'gnu.bin').read_bytes() == expected
assert (a.work / 'llvm.bin').read_bytes() == expected

vectors = []
for width in range(2):
    rows = []
    for seed in range(4):
        row = []
        for reg in range(32):
            value = (reg + 1 + seed * 3) * (0.25 if (reg + seed) % 2 else -0.5)
            bits = int.from_bytes(struct.pack('<d' if width else '<f', value), 'little')
            if not width:
                bits |= (0xdeadbe00 + reg) << 32
            row += [bits, 0xfedcba9876543200 + reg]
        rows.append(row)
    vectors.append(rows)

asm = ['.text', '.global run_one', 'run_one:', 'stp x29,x30,[sp,#-80]!',
       'stp d8,d9,[sp,#16]', 'stp d10,d11,[sp,#32]',
       'stp d12,d13,[sp,#48]', 'stp d14,d15,[sp,#64]',
       'mov x9,x1', 'mov x10,x2', 'msr fpcr,xzr', 'msr fpsr,xzr']
asm += [f'ldp q{i},q{i+1},[x0,#{i*16}]' for i in range(0, 32, 2)]
asm += ['blr x10']
asm += [f'stp q{i},q{i+1},[x9,#{i*16}]' for i in range(0, 32, 2)]
asm += ['ldp d8,d9,[sp,#16]', 'ldp d10,d11,[sp,#32]',
        'ldp d12,d13,[sp,#48]', 'ldp d14,d15,[sp,#64]',
        'ldp x29,x30,[sp],#80', 'ret']
for index, (_, word, _) in enumerate(entries):
    asm += [f'.global f{index}', f'f{index}:', f'.inst {word}', 'ret']
(a.work / 'runner.s').write_text('\n'.join(asm) + '\n')
source = 'typedef unsigned long long U;\nextern void run_one(const U*,U*,void*);\n'
source += '\n'.join(f'extern void f{i}(void);' for i in range(len(entries)))
source += '\nstatic void* fn[]={' + ','.join(f'f{i}' for i in range(len(entries))) + '};\n'
source += 'static unsigned char width[]={' + ','.join(str((w >> 22) & 1) for _, w, _ in entries) + '};\n'
source += 'static const U vec[2][4][64]={'
source += ','.join('{' + ','.join('{' + ','.join(hex(v) + 'ULL' for v in row) + '}'
                                for row in rows) + '}' for rows in vectors) + '};\n'
source += f'static U hashes[{len(entries)}], out[64];\n'
source += '''static U call(U n,U a,U b,U c,U d) {
  register U x0 __asm__("x0")=a, x1 __asm__("x1")=b,
    x2 __asm__("x2")=c, x3 __asm__("x3")=d, x8 __asm__("x8")=n;
  __asm__ volatile("svc #0" : "+r"(x0) : "r"(x1),"r"(x2),"r"(x3),"r"(x8) : "memory");
  return x0;
}
static void maps(void) {
  static char buf[4096];
  U fd=call(56,(U)-100,(U)"/proc/self/maps",0,0), size;
  if ((long long)fd<0) return;
  while ((long long)(size=call(63,fd,(U)buf,sizeof(buf),0))>0)
    call(64,2,(U)buf,size,0);
  call(57,fd,0,0,0);
}
void _start(void) {
  maps();
  for(unsigned i=0;i<sizeof(width);++i) {
    U h=14695981039346656037ULL;
    for(unsigned seed=0;seed<4;++seed) {
      run_one(vec[width[i]][seed],out,fn[i]);
      for(unsigned j=0;j<64;++j) h=(h^out[j])*1099511628211ULL;
    }
    hashes[i]=h;
  }
  register U x0 __asm__("x0")=1, x1 __asm__("x1")=(U)hashes,
    x2 __asm__("x2")=sizeof(hashes), x8 __asm__("x8")=64;
  __asm__ volatile("svc #0" : "+r"(x0) : "r"(x1),"r"(x2),"r"(x8) : "memory");
  x0=0;x8=93;__asm__ volatile("svc #0" : : "r"(x0),"r"(x8) : "memory");
  __builtin_unreachable();
}
'''
(a.work / 'runner.c').write_text(source)
run([a.clang, '--target=aarch64-linux-gnu', '-O2', '-ffreestanding', '-fno-builtin',
     '-fno-stack-protector', '-c', a.work / 'runner.c', '-o', a.work / 'runner-c.o'])
run([a.gnu_prefix + 'as', a.work / 'runner.s', '-o', a.work / 'runner-s.o'])
run([a.gnu_prefix + 'ld', '-static', '-e', '_start', a.work / 'runner-c.o',
     a.work / 'runner-s.o', '-o', a.work / 'oracle'])
output = run([a.qemu, '-cpu', 'max', a.work / 'oracle'])
assert len(output) == len(entries) * 8
(a.work / 'oracle.bin').write_bytes(output)
hashes = struct.unpack('<' + 'Q' * len(entries), output)
lines = ['// Generated by tests/fma-decode/generate-oracle.py (GNU/LLVM + QEMU).',
         'constexpr uint64_t kFmaDecodeVectors[2][4][64] = {']
for rows in vectors:
    lines += ['{'] + ['{' + ','.join(hex(v) + 'ULL' for v in row) + '},' for row in rows] + ['},']
lines += ['};', 'struct FmaDecodeOracle { unsigned group; uint32_t word; uint64_t hash; };',
          'constexpr FmaDecodeOracle kFmaDecodeOracle[] = {']
lines += [f'{{{group}, {hex(word)}, {hex(hashes[i])}ULL}},'
          for i, (group, word, _) in enumerate(entries)]
lines += ['};']
a.output.write_text('\n'.join(lines) + '\n')
report = dict(cases=len(entries), unique_encodings=len(set(w for _, w, _ in entries)),
              observed_encodings=71, executions=4*len(entries),
              gnu=run([a.gnu_prefix + 'as', '--version']).decode().splitlines()[0],
              llvm=run(['llvm-mc-20', '--version']).decode().splitlines()[0],
              qemu=run([a.qemu, '--version']).decode().splitlines()[0])
(a.work / 'report.json').write_text(json.dumps(report, indent=2) + '\n')
print(json.dumps(report, indent=2))
