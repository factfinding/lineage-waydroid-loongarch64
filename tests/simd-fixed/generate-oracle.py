#!/usr/bin/env python3
"""Independently assemble XTN/XTN2, fixed SCVTF/UCVTF and LD2 with GNU+LLVM.
Run AArch64 under QEMU and generate hashes of exact outputs and FPSR in all
four rounding modes. No Berberis decoder or interpreter provides expected data.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--gnu-prefix', required=True)
p.add_argument('--qemu', required=True)
p.add_argument('--work', type=Path, required=True)
p.add_argument('--output', type=Path, required=True)
a = p.parse_args()
a.work.mkdir(parents=True, exist_ok=True)
def run(argv):
    return subprocess.run(list(map(str, argv)), check=True, capture_output=True).stdout
specs = []
for size, (dst, src) in enumerate([('8b', '8h'), ('4h', '4s'), ('2s', '2d')]):
    for high in range(2):
        shape = ['16b', '8h', '4s'][size] if high else dst
        specs.append(('Xtn', f'xtn{"2" if high else ""} v{{d}}.{shape}, v{{n}}.{src}'))
for signed in ['scvtf', 'ucvtf']:
    for dest in ['s', 'd']:
        for src, width in [('w', 32), ('x', 64)]:
            for bits in range(1, width + 1):
                specs.append(('Fixed', f'{signed} {dest}{{d}}, {src}{{n}}, #{bits}'))
for shape, count in [('8b', 16), ('16b', 32), ('4h', 16), ('8h', 32), ('2s', 16), ('4s', 32), ('2d', 32)]:
    for post in ['', f', #{count}', ', x9']:
        specs.append(('Ld2', f'ld2 {{{{v{{d}}.{shape}, v{{e}}.{shape}}}}}, [x{{n}}]{post}'))
aliases = [(0, 1), (1, 1), (31, 31)]
asm = []
for group, spec in specs:
    for d, n in aliases:
        line = spec.format(d=d, n=n, e=(d+1)%32)
        line = line.replace('w31', 'wzr').replace('x31', 'sp' if group == 'Ld2' else 'xzr')
        asm.append(line)
(a.work/'instructions.s').write_text('.text\n'+'\n'.join(asm)+'\n')
run([a.gnu_prefix+'as', a.work/'instructions.s', '-o', a.work/'gnu.o'])
run(['llvm-mc-20', '--triple=aarch64', '--filetype=obj', a.work/'instructions.s', '-o', a.work/'llvm.o'])
for name in ['gnu', 'llvm']:
    run(['llvm-objcopy-20', '--only-section=.text', '-O', 'binary', a.work/(name+'.o'), a.work/(name+'.bin')])
raw = (a.work/'gnu.bin').read_bytes()
assert raw == (a.work/'llvm.bin').read_bytes()
words = struct.unpack('<'+'I'*(len(raw)//4), raw)
inputs = [0, 1, 0xffffffffffffffff, 0x8000000000000000, 0x7fffffffffffffff,
          0x8000000000000001, 0xffffffff, 0x80000001, 0x1000001,
          0x20000000000001, 0x8000018000000000, 0x8000008000000001]
mask = (1<<64)-1
vectors = []
for seed in range(len(inputs)):
    x = inputs[seed] ^ 0xa1ddeb135799cafe
    v = []
    for i in range(64):
        x ^= (x << 13) & mask; x ^= x >> 7; x ^= (x << 17) & mask
        v.append(x & mask)
    vectors.append(v)
# A single case writes two destinations (second zero except LD2), base delta,
# NZCV and FPSR. Save the output pointer in x27, safe from all tested inputs.
program = ['.text', '.global _start', '_start:']
for idx, (group, _) in enumerate(specs):
    for rounding in range(4 if group == 'Fixed' else 1):
        for alias, (d, n) in enumerate(aliases):
            for seed, value in enumerate(inputs):
                for repeat in ([1, 3] if group == 'Xtn' else [1]):
                    program += ['adrp x27, output', 'add x27, x27, :lo12:output',
                                f'adrp x28, v{seed}', f'add x28, x28, :lo12:v{seed}']
                    for r in range(0, 32, 2):
                        program.append(f'ldp q{r}, q{r+1}, [x28, #{r*16}]')
                    program += [f'mov x0, #{rounding<<22}', 'msr fpcr, x0', 'msr fpsr, xzr',
                                'mov x0, #0xb0000000', 'msr nzcv, x0']
                    if group == 'Fixed' and n != 31:
                        program += [f'ldr x{n}, =0x{value:016x}']
                    if group == 'Ld2':
                        program += ['adrp x26, memory', 'add x26, x26, :lo12:memory',
                                    f'add x26, x26, #{seed}', f'mov {"sp" if n == 31 else "x"+str(n)}, x26', 'mov x9, #47']
                    program += [f'.inst 0x{words[idx*3+alias]:08x}']*repeat
                    program += [f'str q{d}, [x27]']
                    if group == 'Ld2':
                        program += [f'str q{(d+1)%32}, [x27, #16]', f'mov x0, {"sp" if n == 31 else "x"+str(n)}', 'sub x0, x0, x26', 'str x0, [x27, #32]']
                    else:
                        program += ['stp xzr, xzr, [x27, #16]', 'str xzr, [x27, #32]']
                    program += ['mrs x0, nzcv', 'str x0, [x27, #40]', 'mrs x0, fpsr', 'str x0, [x27, #48]',
                                'mov x0, #1', 'mov x1, x27', 'mov x2, #56', 'mov x8, #64', 'svc #0',
                                'b 1f', '.ltorg', '1:']
program += ['mov x0, #0', 'mov x8, #93', 'svc #0', '.data', '.balign 16', 'output: .space 64', 'memory:']
program += ['.byte '+','.join(str((i*73+19)%256) for i in range(128))]
for seed, values in enumerate(vectors):
    program += ['.balign 16', f'v{seed}:']+[f'.quad 0x{x:016x}' for x in values]
(a.work/'oracle.s').write_text('\n'.join(program)+'\n')
run([a.gnu_prefix+'as', a.work/'oracle.s', '-o', a.work/'oracle.o'])
run([a.gnu_prefix+'ld', '-static', a.work/'oracle.o', '-o', a.work/'oracle'])
out = run([a.qemu, '-cpu', 'max', a.work/'oracle'])
(a.work/'oracle.bin').write_bytes(out)
lines = ['// Generated by tests/simd-fixed/generate-oracle.py (GNU/LLVM + QEMU).',
         'constexpr uint64_t kFixedInputs[] = {'+','.join(f'0x{x:016x}ULL' for x in inputs)+'};',
         'constexpr uint64_t kFixedVectors[][64] = {']
for values in vectors:
    lines.append('  {'+','.join(f'0x{x:016x}ULL' for x in values)+'},')
lines += ['};', 'enum class FixedGroup { kXtn, kFixed, kLd2 };',
          'struct FixedOracle { const char* name; FixedGroup group; uint32_t code[3]; uint64_t hash[4]; };',
          'constexpr FixedOracle kFixedOracle[] = {']
pos = 0
for idx, (group, name) in enumerate(specs):
    hashes = []
    for rounding in range(4 if group == 'Fixed' else 1):
        h = 14695981039346656037
        for _ in range(3*len(inputs)*(2 if group == 'Xtn' else 1)):
            values = struct.unpack_from('<7Q', out, pos); pos += 56
            assert values[5] == 0xb0000000
            assert not (values[6] & ~16)  # Integer conversion can only be inexact.
            for v in values:
                h = ((h ^ v)*1099511628211)&mask
        hashes.append(h)
    codes = ','.join(f'0x{x:08x}' for x in words[idx*3:idx*3+3])
    lines.append('  {'+json.dumps(name)+f', FixedGroup::k{group}, {{{codes}}}, '+'{'+','.join(f'0x{x:016x}ULL' for x in hashes)+'}},')
assert pos == len(out)
lines += ['};', '']
a.output.write_text('\n'.join(lines))
report = dict(forms=len(specs), encodings=len(words), executions=len(out)//56,
              gnu=run([a.gnu_prefix+'as','--version']).decode().splitlines()[0],
              llvm=run(['llvm-mc-20','--version']).decode().splitlines()[0],
              qemu=run([a.qemu,'--version']).decode().splitlines()[0])
(a.work/'report.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps(report, indent=2))
