#!/usr/bin/env python3
"""Cross-assemble with GNU/LLVM, execute with QEMU, emit LA64 test fixtures.

No Berberis decoder or interpreter is used to obtain either encoding or result.
Requires aarch64 GNU binutils, llvm-mc/llvm-objcopy, and qemu-aarch64.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--gnu-prefix', default='aarch64-linux-gnu-')
p.add_argument('--llvm-mc', default='llvm-mc-20')
p.add_argument('--llvm-objcopy', default='llvm-objcopy-20')
p.add_argument('--qemu', default='qemu-aarch64')
p.add_argument('--work', type=Path, required=True)
p.add_argument('--output', type=Path, required=True)
a = p.parse_args()
a.work.mkdir(parents=True, exist_ok=True)
def run(args):
    return subprocess.run([str(x) for x in args], check=True, capture_output=True).stdout
specs = []
def add(group, text):
    specs.append((group, text))
for op in ['aese', 'aesd', 'aesmc', 'aesimc']:
    add('Crypto', f'{op} v{{d}}.16b, v{{n}}.16b')
for op in ['sha1c', 'sha1p', 'sha1m']:
    add('Crypto', f'{op} q{{d}}, s{{n}}, v{{m}}.4s')
add('Crypto', 'sha1su0 v{d}.4s, v{n}.4s, v{m}.4s')
for op in ['sha256h', 'sha256h2']:
    add('Crypto', f'{op} q{{d}}, q{{n}}, v{{m}}.4s')
add('Crypto', 'sha256su1 v{d}.4s, v{n}.4s, v{m}.4s')
add('Crypto', 'sha1h s{d}, s{n}')
for op in ['sha1su1', 'sha256su0']:
    add('Crypto', f'{op} v{{d}}.4s, v{{n}}.4s')
for ty in ['w', 'x']:
    for op in ['rbit', 'rev16', 'rev', 'clz', 'cls'] + (['rev32'] if ty == 'x' else []):
        add('Bit', f'{op} {ty}{{d}}, {ty}{{n}}')
for form, width in [('8b', 8), ('16b', 8), ('4h', 16), ('8h', 16), ('2s', 32), ('4s', 32), ('2d', 64)]:
    for op in ['add', 'sub'] + (['mul'] if width < 64 else []):
        add('Simd', f'{op} v{{d}}.{form}, v{{n}}.{form}, v{{m}}.{form}')
    for op in ['shl', 'ushr', 'sshr']:
        shifts = [0, 1, width - 1] if op == 'shl' else [1, width // 2, width]
        for shift in shifts:
            add('Simd', f'{op} v{{d}}.{form}, v{{n}}.{form}, #{shift}')
    if width < 64:
        for op in ['clz', 'cls']:
            add('Simd', f'{op} v{{d}}.{form}, v{{n}}.{form}')
for form in ['8b', '16b']:
    for op in ['not', 'rbit']:
        add('Simd', f'{op} v{{d}}.{form}, v{{n}}.{form}')
    for op in ['orn', 'bit', 'bif']:
        add('Simd', f'{op} v{{d}}.{form}, v{{n}}.{form}, v{{m}}.{form}')
aliases = [(0, 1, 2), (1, 1, 2), (2, 1, 2), (0, 1, 1), (31, 31, 31)]
asm = []
for group, text in specs:
    for d, n, m in aliases:
        line = text.format(d=d, n=n, m=m)
        if group == 'Bit':
            line = line.replace('w31', 'wzr').replace('x31', 'xzr')
        asm.append(line)
source = a.work / 'instructions.s'
source.write_text('.text\n' + '\n'.join(asm) + '\n')
gnu_o, llvm_o = a.work/'gnu.o', a.work/'llvm.o'
run([a.gnu_prefix+'as', '-march=armv8-a+crypto', source, '-o', gnu_o])
run([a.llvm_mc, '--triple=aarch64', '--mattr=+neon,+crypto', '--filetype=obj', source, '-o', llvm_o])
for name, obj in [('gnu', gnu_o), ('llvm', llvm_o)]:
    run([a.llvm_objcopy, '--only-section=.text', '-O', 'binary', obj, a.work/(name+'.bin')])
raw = (a.work/'gnu.bin').read_bytes()
assert raw == (a.work/'llvm.bin').read_bytes()
words = struct.unpack('<'+'I'*(len(raw)//4), raw)
assert len(words) == len(asm)
mask = (1 << 64) - 1
def random(x):
    x ^= (x << 13) & mask
    x ^= x >> 7
    x ^= (x << 17) & mask
    return x & mask
initial = []
for seed in range(6):
    x = 0xa1ddeb135799cafe ^ seed
    values = []
    for i in range(95):
        x = random(x)
        values.append(0 if seed == 0 else mask if seed == 1 else
                      (0x8000000080000000 if i & 1 else 0x7fffffff7fffffff) if seed == 2 else x)
    initial.append(values)
# Per record: one destination (128 bits, GPR padded with zero), then NZCV.
program = ['.text', '.global _start', '_start:', 'sub sp, sp, #32']
for i, (group, _) in enumerate(specs):
    for alias, (d, n, m) in enumerate(aliases):
        for seed in range(6):
            for repeat in [1, 3]:
                program += [f'adrp x28, init{seed}', f'add x28, x28, :lo12:init{seed}', 'add x28, x28, #248']
                for r in range(0, 32, 2):
                    program.append(f'ldp q{r}, q{r+1}, [x28, #{r*16}]')
                program += ['mov x0, #0xb0000000', 'msr nzcv, x0', 'sub x28, x28, #248']
                for r in range(0, 28, 2):
                    program.append(f'ldp x{r}, x{r+1}, [x28, #{r*8}]')
                program += ['ldr x30, [x28, #240]', 'ldr x29, [x28, #232]', 'ldr x28, [x28, #224]']
                program += [f'.inst 0x{words[i*5+alias]:08x}'] * repeat
                if group == 'Bit':
                    program += [f'str {"xzr" if d == 31 else "x"+str(d)}, [sp]', 'str xzr, [sp, #8]']
                else:
                    program += [f'str q{d}, [sp]']
                program += ['mrs x0, nzcv', 'str x0, [sp, #16]', 'mov x0, #1', 'mov x1, sp', 'mov x2, #24', 'mov x8, #64', 'svc #0']
program += ['mov x0, #0', 'mov x8, #93', 'svc #0', '.data', '.balign 16']
for seed, values in enumerate(initial):
    program += [f'init{seed}:'] + [f'.quad 0x{x:016x}' for x in values]
(a.work/'oracle.s').write_text('\n'.join(program)+'\n')
run([a.gnu_prefix+'as', '-march=armv8-a+crypto', a.work/'oracle.s', '-o', a.work/'oracle.o'])
run([a.gnu_prefix+'ld', '-static', a.work/'oracle.o', '-o', a.work/'oracle'])
outputs = run([a.qemu, '-cpu', 'max', a.work/'oracle'])
assert len(outputs) == len(specs)*5*6*2*24
(a.work/'oracle.bin').write_bytes(outputs)
lines = ['// Generated by tests/crypto-simd/generate-oracle.py; see its README.',
         '// Encodings: GNU as + LLVM. Results: QEMU AArch64, independently of Berberis.',
         'constexpr uint64_t kCryptoSimdInputs[6][95] = {']
for values in initial:
    lines.append('    {' + ', '.join(f'0x{x:016x}ULL' for x in values) + '},')
lines += ['};', 'enum class OracleGroup { kCrypto, kBit, kSimd };',
          'struct CryptoSimdOracle { const char* name; OracleGroup group; uint32_t code[5]; uint64_t hash; };',
          'constexpr CryptoSimdOracle kCryptoSimdOracle[] = {']
pos = 0
for i, (group, name) in enumerate(specs):
    h = 14695981039346656037
    for _ in range(5*6*2):
        lo, hi, flags = struct.unpack_from('<QQQ', outputs, pos)
        assert flags == 0xb0000000
        pos += 24
        for value in [lo, hi]:
            h = ((h ^ value) * 1099511628211) & mask
    codes = ', '.join(f'0x{x:08x}' for x in words[i*5:i*5+5])
    lines.append(f'    {{"{name}", OracleGroup::k{group}, {{{codes}}}, 0x{h:016x}ULL}},')
lines += ['};', '']
a.output.write_text('\n'.join(lines))
report = {'specifications':len(specs), 'independently_assembled_encodings':len(words),
          'oracle_executions':len(specs)*5*6*2,
          'gnu_as':run([a.gnu_prefix+'as','--version']).decode().splitlines()[0],
          'llvm':run([a.llvm_mc,'--version']).decode().splitlines()[0],
          'qemu':run([a.qemu,'--version']).decode().splitlines()[0]}
(a.work/'report.json').write_text(json.dumps(report, indent=2)+'\n')
print(json.dumps(report, indent=2))
