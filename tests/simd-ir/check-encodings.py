#!/usr/bin/env python3
"""Assemble independent AArch64 fixtures and check the SIMD IR decoder on host."""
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
header = ROOT / 'lineage-waydroid-23.2/frameworks/libs/binary_translation/lite_translator/include'
fixtures = []

def add(asm, op, q, rd=0, rn=0, rm=0, size=None, value=None):
    fixtures.append((asm, op, q, rd, rn, rm, size, value))

for q, count in [(False, 8), (True, 16)]:
    for name, op in [('and', 'And'), ('orr', 'Orr'), ('eor', 'Eor'), ('bic', 'Bic'), ('orn', 'Orn')]:
        for rd in [0, 1, 31]:
            for rn in [0, 1, 31]:
                for rm in [0, 1, 31]:
                    add(f'{name} v{rd}.{count}b,v{rn}.{count}b,v{rm}.{count}b', op, q, rd, rn, rm)
    for rn in [0, 1, 31]:
        add(f'not v0.{count}b,v{rn}.{count}b', 'Not', q, rn=rn)
    for size, lane in enumerate('bhsd'):
        if not q and size == 3:
            continue
        lanes = count // (1 << size)
        for op in ['add', 'sub']:
            for rd, rn, rm in [(0, 1, 2), (0, 0, 0), (31, 31, 1)]:
                add(f'{op} v{rd}.{lanes}{lane},v{rn}.{lanes}{lane},v{rm}.{lanes}{lane}',
                    op.title(), q, rd, rn, rm, size)
    for imm in [0, 1, 31, 128, 255]:
        for bits, lane in [(8, 'b'), (16, 'h'), (32, 's')]:
            for shift in range(0, bits, 8):
                for inv in ([False] if bits == 8 else [False, True]):
                    name = 'mvni' if inv else 'movi'
                    modifier = '' if bits == 8 else f',lsl #{shift}'
                    value = imm << shift
                    if inv:
                        value ^= (1 << bits) - 1
                    low = sum(value << offset for offset in range(0, 64, bits))
                    add(f'{name} v0.{count * 8 // bits}{lane},#{imm}{modifier}', 'Constant', q,
                        value=(low, low if q else 0))
        for shift in [8, 16]:
            for inv in [False, True]:
                value = (imm << shift) | ((1 << shift) - 1)
                if inv:
                    value ^= (1 << 32) - 1
                low = value | (value << 32)
                add(f'{"mvni" if inv else "movi"} v0.{count // 4}s,#{imm},msl #{shift}',
                    'Constant', q, value=(low, low if q else 0))
    for mask in [0, 1, 85, 128, 255]:
        low = sum(255 << (i * 8) for i in range(8) if mask & (1 << i))
        dst = 'v0.2d' if q else 'd0'
        add(f'movi {dst},#{low}', 'Constant', q, value=(low, low if q else 0))
asm = a.output / 'fixtures.s'
asm.write_text('.text\n' + '\n'.join(x[0] for x in fixtures) + '\n')
obj, binary = a.output / 'fixtures.o', a.output / 'fixtures.bin'
subprocess.run([clang / 'clang', '--target=aarch64-linux-gnu', '-c', asm, '-o', obj], check=True)
subprocess.run([clang / 'llvm-objcopy', '-O', 'binary', '--only-section=.text', obj, binary], check=True)
words = struct.unpack('<' + 'I' * len(fixtures), binary.read_bytes())
checks = []
for word, (asm, op, q, rd, rn, rm, size, value) in zip(words, fixtures):
    checks.append(f'{{ auto n = DecodeSimdIR(0x{word:08x}); assert(n); '
                  f'assert(n->op == SimdIROp::k{op}); assert(n->q == {int(q)}); assert(n->dst == {rd});')
    if op != 'Constant':
        checks.append(f'assert(n->src == {rn});')
        if op != 'Not':
            checks.append(f'assert(n->src2 == {rm});')
    if size is not None:
        checks.append(f'assert(n->size == {size});')
    if value is not None:
        checks.append(f'assert(n->value.low == UINT64_C({value[0]})); '
                      f'assert(n->value.high == UINT64_C({value[1]}));')
    checks.append('}')
probe = a.output / 'probe.cc'
probe.write_text('#include <cassert>\n#include "berberis/lite_translator/arm64_simd_ir.h"\n'
                 'using namespace berberis::arm64;\nint main() {\n' + '\n'.join(checks) + '\n}\n')
subprocess.run(['c++', '-std=c++20', '-O2', '-I', header, probe, '-o', a.output / 'probe'], check=True)
subprocess.run([a.output / 'probe'], check=True)
print(f'{len(fixtures)} independently assembled SIMD encodings passed')
