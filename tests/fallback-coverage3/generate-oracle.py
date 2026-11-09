#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""GNU/LLVM encoding agreement and independent AArch64 QEMU result oracle."""

import argparse
import json
import struct
import subprocess
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--work", type=Path, required=True)
p.add_argument("--output", type=Path, required=True)
p.add_argument("--gnu-prefix", default="aarch64-linux-gnu-")
p.add_argument("--qemu", default="qemu-aarch64")
p.add_argument("--clang", default="clang")
a = p.parse_args()
a.work.mkdir(parents=True, exist_ok=True)
gnu = a.gnu_prefix
qemu = a.qemu


def run(argv, **kw):
    return subprocess.run(
        list(map(str, argv)), check=True, capture_output=True, **kw
    ).stdout


specs = []


def add(group, name, variants):
    specs.append((group, name, variants))


# Families observed in the September 24 multi-application profile.
for size, shape in enumerate(['b','h','s','d']):
    add('Plain', 'MOV_scalar_'+shape,
        [f'mov {shape}{{d}}, v{{n}}.{shape}[{i}]' for i in range(16 >> size)])
    for q in (0,1):
        if size==3 and not q: continue
        lanes=(16 if q else 8)>>size
        shapeq=f'{lanes}{shape}'
        add('Plain','DUP_'+shapeq,[f'dup v{{d}}.{shapeq}, v{{n}}.{shape}[{i}]' for i in range(16>>size)])
        for op in ['zip1','zip2','uzp1','uzp2','trn1','trn2','addp','ushl']:
            add('Plain',op+'_'+shapeq,[f'{op} v{{d}}.{shapeq}, v{{n}}.{shapeq}, v{{m}}.{shapeq}'])
        add('Plain','NEG_'+shapeq,[f'neg v{{d}}.{shapeq}, v{{n}}.{shapeq}'])
        if size<3:
            for op in ['mla','mls']:
                add('Plain',op+'_'+shapeq,[f'{op} v{{d}}.{shapeq}, v{{n}}.{shapeq}, v{{m}}.{shapeq}'])
        add('Memory','ST2_'+shapeq,
            [f'st2 {{{{v{{r0}}.{shapeq}, v{{r1}}.{shapeq}}}}}, [{{base}}]{post}' for post in ['',f', #{32 if q else 16}',', x9']])
    if size<3:
        for q in (0,1):
            suffix='2' if q else ''
            dest=f'{8>>size}{"hsd"[size]}'
            src=f'{(16 if q else 8)>>size}{shape}'
            add('Plain','USHLL'+suffix+'_'+dest,
                [f'ushll{suffix} v{{d}}.{dest}, v{{n}}.{src}, #{shift}' for shift in range(8<<size)])
            for op in ['uaddw','usubw','umlal','umull']:
                first=dest if op in ['uaddw','usubw'] else src
                add('Plain',op+suffix+'_'+dest,[f'{op}{suffix} v{{d}}.{dest}, v{{n}}.{first}, v{{m}}.{src}'])
for q in (0,1):
    suffix='2' if q else ''
    add('Plain', 'PMULL'+suffix+'_b',[f'pmull{suffix} v{{d}}.8h,v{{n}}.{16 if q else 8}b,v{{m}}.{16 if q else 8}b'])
    add('Plain', 'PMULL'+suffix+'_d',[f'pmull{suffix} v{{d}}.1q,v{{n}}.{2 if q else 1}d,v{{m}}.{2 if q else 1}d'])
add('Plain','USHL_d',['ushl d{d},d{n},d{m}'])
aliases = [(0, 1, 2), (1, 1, 1), (31, 31, 0)]
entries = []
asm = []
for group, name, variants in specs:
    for variant in variants:
        codes = []
        for d, n, m in aliases:
            values = dict(
                d=d,
                n=n,
                m=m,
                base="sp" if n == 31 else f"x{n}",
                **{f"r{i}": (d + i) & 31 for i in range(4)},
            )
            line = variant.format(**values)
            if group == "Umov":
                line = line.replace("w31,", "wzr,").replace("x31,", "xzr,")
            asm.append(line)
        entries.append((group, name))
(a.work / "instructions.s").write_text(".arch armv8-a+crypto\n.text\n" + "\n".join(asm) + "\n")
run([gnu + "as", a.work / "instructions.s", "-o", a.work / "gnu.o"])
run(
    [
        "llvm-mc-20",
        "--triple=aarch64",
        "--mattr=+crypto",
        "--filetype=obj",
        a.work / "instructions.s",
        "-o",
        a.work / "llvm.o",
    ]
)
for name in ["gnu", "llvm"]:
    run(
        [
            "llvm-objcopy-20",
            "--only-section=.text",
            "-O",
            "binary",
            a.work / (name + ".o"),
            a.work / (name + ".bin"),
        ]
    )
raw = (a.work / "gnu.bin").read_bytes()
assert raw == (a.work / "llvm.bin").read_bytes()
words = struct.unpack("<" + "I" * (len(raw) // 4), raw)
# Four independent initial states. Every vector register has distinct bytes.
mask = (1 << 64) - 1
vectors = []
for seed in range(4):
    x = 0xA1DDEB135799CAFE ^ (seed * 0x12345)
    v = []
    for i in range(64):
        x ^= (x << 13) & mask
        x ^= x >> 7
        x ^= (x << 17) & mask
        v.append((x & mask) if seed >= 2 else (0 if seed == 0 else mask))
    vectors.append(v)
funcs = [".text"]
for i, w in enumerate(words):
    funcs += [f".global f{i}", f"f{i}: .inst 0x{w:08x}", "ret"]
funcs += [
    ".global run_one",
    "run_one:",
    "stp x19, x20, [sp, #-160]!",
    "stp x21, x22, [sp, #16]",
    "stp x23, x24, [sp, #32]",
    "stp x25, x26, [sp, #48]",
    "stp x27, x28, [sp, #64]",
    "stp x29, x30, [sp, #80]",
    "stp d8, d9, [sp, #96]",
    "stp d10, d11, [sp, #112]",
    "stp d12, d13, [sp, #128]",
    "stp d14, d15, [sp, #144]",
    "mov x24, sp",
    "mov x28, x0",
    "mov x27, x1",
    "mov x25, x2",
    "mov x26, x3",
    "msr fpcr, xzr",
    "msr fpsr, xzr",
    "mov x19, #0xb0000000",
    "msr nzcv, x19",
]
for r in range(0, 32, 2):
    funcs += [f"ldp q{r}, q{r+1}, [x28, #{r*16}]"]
funcs += ["mov x0, #0x1122", "mov x1, x26", "mov sp, x26", "mov x9, #47", "blr x25"]
for r in range(0, 32, 2):
    funcs += [f"stp q{r}, q{r+1}, [x27, #{r*16}]"]
funcs += [
    "str x0, [x27, #512]",
    "str x1, [x27, #520]",
    "mov x19, sp",
    "sub x19, x19, x26",
    "str x19, [x27, #528]",
    "mrs x19, nzcv",
    "str x19, [x27, #536]",
    "mrs x19, fpsr",
    "str x19, [x27, #544]",
    "mov sp, x24",
    "ldp x19, x20, [sp]",
    "ldp x21, x22, [sp, #16]",
    "ldp x23, x24, [sp, #32]",
    "ldp x25, x26, [sp, #48]",
    "ldp x27, x28, [sp, #64]",
    "ldp x29, x30, [sp, #80]",
    "ldp d8, d9, [sp, #96]",
    "ldp d10, d11, [sp, #112]",
    "ldp d12, d13, [sp, #128]",
    "ldp d14, d15, [sp, #144]",
    "add sp, sp, #160",
    "ret",
]
(a.work / "runner.s").write_text("\n".join(funcs) + "\n")
source = (
    """typedef unsigned long long U; typedef unsigned char B;
extern void run_one(U*,U*,void*,B*);
static U vec[4][64] = {"""
    + ",".join("{" + ",".join(hex(v) + "ULL" for v in row) + "}" for row in vectors)
    + """};
"""
    + "".join(f"extern void f{i}(void);\n" for i in range(len(words)))
    + """
static void *fn[] = {"""
    + ",".join(f"f{i}" for i in range(len(words)))
    + """};
static unsigned char group[] = {"""
    + ",".join(str({"Plain": 0, "Umov": 1, "Memory": 2}[g]) for g, n in entries)
    + """};
static U out[69], hashes["""
    + str(len(entries))
    + """]; static B memory[128];
static U hash(U h,U v) {return (h^v)*1099511628211ULL;}
void _start(void) {
 for (unsigned i=0;i<sizeof(group);++i) {
  U h=14695981039346656037ULL;
  for(unsigned alias=0;alias<3;++alias) for(unsigned seed=0;seed<4;++seed) {
   for(unsigned j=0;j<128;++j)memory[j]=(B)(j*73+19);
   B* base=memory+seed;
   run_one(vec[seed],out,fn[i*3+alias],base);
   for(unsigned j=0;j<64;++j)h=hash(h,out[j]);
   U extra=group[i]==1 ? (alias==2 ? 0 : out[64+(alias==1)]) :
           group[i]==2 ? (alias==2 ? out[66] : out[65]-(U)base) : 0;
   h=hash(h,extra);h=hash(h,out[67]);h=hash(h,out[68]);
   for(unsigned j=0;j<128;++j)h=hash(h,memory[j]);
  }
  hashes[i]=h;
 }
 register U x0 __asm__("x0")=1, x1 __asm__("x1")=(U)hashes,
  x2 __asm__("x2")=sizeof(hashes), x8 __asm__("x8")=64;
 __asm__ volatile("svc #0" : "+r"(x0) : "r"(x1),"r"(x2),"r"(x8) : "memory");
 x0=0;x8=93;__asm__ volatile("svc #0" : : "r"(x0),"r"(x8) : "memory");
 __builtin_unreachable();
}
"""
)
(a.work / "runner.c").write_text(source)
clang = a.clang
run(
    [
        clang,
        "--target=aarch64-linux-gnu",
        "-O2",
        "-ffreestanding",
        "-fno-builtin",
        "-fno-stack-protector",
        "-c",
        a.work / "runner.c",
        "-o",
        a.work / "runner-c.o",
    ]
)
run([gnu + "as", a.work / "runner.s", "-o", a.work / "runner-s.o"])
run(
    [
        gnu + "ld",
        "-static",
        "-e",
        "_start",
        a.work / "runner-c.o",
        a.work / "runner-s.o",
        "-o",
        a.work / "oracle",
    ]
)
out = run([qemu, "-cpu", "max", a.work / "oracle"])
assert len(out) == 8 * len(entries)
(a.work / "oracle.bin").write_bytes(out)
hashes = struct.unpack("<" + "Q" * len(entries), out)
lines = [
    "// Generated by tests/fallback-coverage3/generate-oracle.py (GNU/LLVM + QEMU).",
    "enum class Coverage3Group { kPlain, kUmov, kMemory };",
    "struct Coverage3Oracle { const char* name; Coverage3Group group; uint32_t code[3]; uint64_t hash; };",
    "constexpr uint64_t kCoverage3Vectors[4][64] = {",
]
lines += ["{" + ",".join(hex(v) + "ULL" for v in row) + "}," for row in vectors]
lines += ["};", "constexpr Coverage3Oracle kCoverage3Oracle[] = {"]
for i, (group, name) in enumerate(entries):
    lines += [
        "{"
        + json.dumps(name)
        + f", Coverage3Group::k{group}, "
        + "{"
        + ",".join(hex(w) for w in words[3 * i : 3 * i + 3])
        + "}, "
        + hex(hashes[i])
        + "ULL},"
    ]
lines += ["};", f"constexpr unsigned kCoverage3FamilyCount = {len(specs)};"]
a.output.write_text("\n".join(lines) + "\n")
report = dict(
    families=len(specs),
    variants=len(entries),
    encodings=len(words),
    executions=len(entries) * 12,
    gnu=run([gnu + "as", "--version"]).decode().splitlines()[0],
    llvm=run(["llvm-mc-20", "--version"]).decode().splitlines()[0],
    qemu=run([qemu, "--version"]).decode().splitlines()[0],
)
(a.work / "report.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
