#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Independently assemble and execute all S/D scalar FCVTZS/FCVTZU forms."""

import argparse
import json
from pathlib import Path
import random
import struct
import subprocess

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--work", type=Path, required=True)
p.add_argument("--output", type=Path, required=True)
p.add_argument("--gnu-prefix", default="aarch64-linux-gnu-")
p.add_argument("--qemu", default="qemu-aarch64")
p.add_argument("--clang", default="clang")
a = p.parse_args()
a.work.mkdir(parents=True, exist_ok=True)


def run(args, **kwargs):
    return subprocess.run(
        list(map(str, args)), check=True, capture_output=True, **kwargs
    ).stdout


values = []
for width, frac, bias in [(32, 23, 127), (64, 52, 1023)]:
    sign = 1 << (width - 1)
    inf = ((1 << (width - frac - 1)) - 1) << frac
    v = [
        0,
        1,
        (1 << frac) - 1,
        1 << frac,
        inf,
        inf + 1,
        inf + (1 << (frac - 1)),
        inf + (1 << (frac - 1)) + 1,
        inf - 1,
    ]
    for exp in [-65, -64, -63, -33, -32, -31, -16, -15, -1, 0, 1, 23, 31, 32, 52, 63, 64]:
        v.extend(((bias + exp) << frac) + delta for delta in [-1, 0, 1])
    for value in [2147483647.5,2147483648.0,2147483648.5,2147483649.0,4294967295.5]:
        bits = struct.unpack("<Q" if width == 64 else "<I", struct.pack("<d" if width == 64 else "<f", value))[0]
        v.extend(bits + delta for delta in [-1,0,1])
    v += [x | sign for x in v]
    rng = random.Random(0x123467 + width)
    v += [rng.getrandbits(width) for _ in range(256)]
    values.append(v)
assert len(values[0]) == len(values[1])
entries = []
asm = []
for op in ["fcvtzs", "fcvtzu"]:
    for dest in ["w", "x"]:
        for source in ["s", "d"]:
            for fractional in range(1, (64 if dest == 'x' else 32) + 1):
                entries.append((f"{op}_{dest}_{source}_{fractional}", 64 if source == "d" else 32))
                for d, n in [(10, 0), (11, 31), (31, 1)]:
                    reg = dest + (str(d) if d != 31 else "zr")
                    asm.append(f"{op} {reg}, {source}{n}, #{fractional}")
(a.work / "instructions.s").write_text(".text\n" + "\n".join(asm) + "\n")
run([a.gnu_prefix + "as", a.work / "instructions.s", "-o", a.work / "gnu.o"])
run(
    [
        "llvm-mc-20",
        "--triple=aarch64",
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
funcs = [".text"]
for i, w in enumerate(words):
    funcs += [f".global f{i}", f"f{i}: .inst 0x{w:08x}", "ret"]
funcs += [
    ".global run_one",
    "run_one:",
    "stp x29,x30,[sp,#-16]!",
    "msr fpcr,x3",
    "mov x6,#2",
    "movk x6,#0x0800,lsl#16",
    "msr fpsr,x6",
    "mov x6,#0xb0000000",
    "msr nzcv,x6",
    "ldr q0,[x0]",
    "ldr q1,[x0]",
    "ldr q31,[x0]",
    "mov x10,#0x1122",
    "mov x11,#0x3344",
    "blr x2",
    "stp q0,q1,[x1]",
    "str q31,[x1,#32]",
    "mrs x6,nzcv",
    "mrs x7,fpsr",
    "stp x6,x7,[x1,#48]",
    "stp x10,x11,[x1,#64]",
    "ldp x29,x30,[sp],#16",
    "ret",
]
(a.work / "runner.s").write_text("\n".join(funcs) + "\n")
source = (
    """typedef unsigned long long U;
extern void run_one(U*,U*,void*,U);
static U values[2]["""
    + str(len(values[0]))
    + """]={"""
    + ",".join("{" + ",".join(hex(x) + "ULL" for x in v) + "}" for v in values)
    + """};
"""
    + "".join(f"extern void f{i}(void);\n" for i in range(len(words)))
    + """
static void* fn[]={"""
    + ",".join(f"f{i}" for i in range(len(words)))
    + """};
static U hashes[384];
void _start(void) {
 for(unsigned i=0;i<384;++i) {
  U h=14695981039346656037ULL;
  for(unsigned alias=0;alias<3;++alias)for(unsigned control=0;control<16;++control)
   for(unsigned seed=0;seed<sizeof(values[0])/sizeof(U);++seed) {
    U src[2]={0,0},out[10]; unsigned within=i%192; unsigned wide=within<64 ? within>=32 : within>=128;
    for(unsigned lane=0;lane<(wide?2:4);++lane) {
     U value=values[wide][(seed+lane*17)%(sizeof(values[0])/sizeof(U))];
     if(wide)src[lane]=value;else src[lane/2]|=value<<((lane%2)*32);
    }
    U fpcr=((U)(control&3)<<22)|((U)(control>>2)<<24);
    run_one(src,out,fn[i*3+alias],fpcr);
    for(unsigned j=0;j<10;++j)h=(h^out[j])*1099511628211ULL;
   }
  hashes[i]=h;
 }
 register U x0 __asm__("x0")=1,x1 __asm__("x1")=(U)hashes,x2 __asm__("x2")=sizeof(hashes),x8 __asm__("x8")=64;
 __asm__ volatile("svc #0" : "+r"(x0) : "r"(x1),"r"(x2),"r"(x8) : "memory");
 x0=0;x8=93;__asm__ volatile("svc #0" : : "r"(x0),"r"(x8) : "memory");__builtin_unreachable();
}
"""
)
(a.work / "runner.c").write_text(source)
run(
    [
        a.clang,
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
run([a.gnu_prefix + "as", a.work / "runner.s", "-o", a.work / "runner-s.o"])
run(
    [
        a.gnu_prefix + "ld",
        "-static",
        "-e",
        "_start",
        a.work / "runner-c.o",
        a.work / "runner-s.o",
        "-o",
        a.work / "oracle",
    ]
)
out = run([a.qemu, "-cpu", "max", a.work / "oracle"])
assert len(out) == 8 * len(entries)
(a.work / "oracle.bin").write_bytes(out)
hashes = struct.unpack("<384Q", out)
lines = [
    "// Generated by tests/fallback-coverage3/generate-fixed-oracle.py (GNU/LLVM + QEMU).",
    f"constexpr uint64_t kFixedFcvtValues[2][{len(values[0])}] = {{",
]
lines += ["{" + ",".join(hex(v) + "ULL" for v in row) + "}," for row in values]
lines += [
    "};",
    "struct FixedFcvtOracle { const char* name; unsigned width; uint32_t code[3]; uint64_t hash; };",
    "constexpr FixedFcvtOracle kFixedFcvtOracle[] = {",
]
for i, (name, width) in enumerate(entries):
    lines += [
        "{"
        + json.dumps(name)
        + f", {width}, "
        + "{"
        + ",".join(hex(w) for w in words[3 * i : 3 * i + 3])
        + "}, "
        + hex(hashes[i])
        + "ULL},"
    ]
lines += ["};"]
a.output.write_text("\n".join(lines) + "\n")
report = dict(
    variants=len(entries),
    encodings=len(words),
    executions=len(entries) * 3 * 16 * len(values[0]),
    gnu=run([a.gnu_prefix + "as", "--version"]).decode().splitlines()[0],
    llvm=run(["llvm-mc-20", "--version"]).decode().splitlines()[0],
    qemu=run([a.qemu, "--version"]).decode().splitlines()[0],
)
(a.work / "report.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
