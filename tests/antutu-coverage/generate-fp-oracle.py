#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Independently assemble and execute all S/D vector FCVTZS/FCVTZU forms."""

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
        inf + (1 << (frac - 1)) + 31,
        inf - 1,
    ]
    for exp in [1 - bias, 2 - bias, -2, -1, 0, 1, 23, 31, 32, 52, 63, 64]:
        v.extend(((bias + exp) << frac) + delta for delta in [-1, 0, 1])
    v += [x | sign for x in v]
    rng = random.Random(0x789 + width)
    v += [rng.getrandbits(width) for _ in range(38)]
    if width == 32:
        extra=[(exp<<23)+delta for exp in (101,102,112,113,142,143,144,253,254) for delta in (-1,0,1)]
        extra += [0x1fffff,0x200000,0x200001,0x3fffff,0x400000,0x400001,0x477fefff,0x477ff000]
        v[-38:]=extra+[0x33800000,0xb3800000,0x387fe000]
    else:
        v[-6:]=[0xfffffffffffff,0x10000000000000,0x3ffffffffffff,0x4000000000000,0x7fd0000000000000,0x7fe0000000000000]
    assert len(v) == 128
    values.append(v)
half=[0,1,2,0x1ff,0x200,0x3ff,0x400,0x401,0x3bff,0x3c00,0x3c01,0x7bff,0x7c00,0x7c01,0x7dff,0x7e00,0x7fff]
half += [x|0x8000 for x in half]
rng=random.Random(0x12345)
half += [rng.getrandbits(16) for _ in range(128-len(half))]
values.append(half)
entries = []
asm = []


def add(name, width, form, general=False):
    entries.append((name, width, general))
    for d, n, m in [(0, 1, 2), (1, 1, 1), (31, 31, 0)]:
        line = (
            form.format(d=d, n=n, m=m)
            .replace("x31,", "xzr,")
            .replace("w31,", "wzr,")
            .replace(",x31", ",xzr")
            .replace(",w31", ",wzr")
        )
        asm.append(line)


for width in [32,64]:
    elem="s" if width==32 else "d"
    for shape in ([elem,"2s","4s"] if width==32 else [elem,"2d"]):
        dst=elem+"{d}" if shape==elem else "v{d}."+shape
        src=elem+"{n}" if shape==elem else "v{n}."+shape
        add("frecpe_"+shape,width,f"frecpe {dst},{src}")
for op in ["fmaxv","fminv","fmaxnmv","fminnmv"]:
    add(op,32,f"{op} s{{d}},v{{n}}.4s")
for high in (0,1):
    suffix="2" if high else ""
    add("fcvtl"+suffix,16,f"fcvtl{suffix} v{{d}}.4s,v{{n}}.{8 if high else 4}h")
    add("fcvtn"+suffix,32,f"fcvtn{suffix} v{{d}}.{8 if high else 4}h,v{{n}}.4s")
(a.work / "instructions.s").write_text(
    ".arch armv8-a+crc\n.text\n" + "\n".join(asm) + "\n"
)
run([a.gnu_prefix + "as", a.work / "instructions.s", "-o", a.work / "gnu.o"])
run(
    [
        "llvm-mc-20",
        "--triple=aarch64",
        "--mattr=+crc",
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
    "stp x19,x20,[sp,#-32]!",
    "stp x29,x30,[sp,#16]",
    "mov x19,x1",
    "mov x20,x2",
    "msr fpcr,x3",
    "mov x6,#2",
    "movk x6,#0x0800,lsl#16",
    "msr fpsr,x6",
    "mov x6,#0xb0000000",
    "msr nzcv,x6",
    "ldr q1,[x0]",
    "ldr q2,[x0,#16]",
    "ldr q0,[x0,#32]",
    "ldr q31,[x0,#48]",
    "ldr x1,[x0,#16]",
    "ldr x2,[x0,#32]",
    "ldr x0,[x0]",
    "blr x20",
    "stp q0,q1,[x19]",
    "stp q2,q31,[x19,#32]",
    "stp x0,x1,[x19,#64]",
    "mrs x6,nzcv",
    "mrs x7,fpsr",
    "stp x6,x7,[x19,#80]",
    "ldp x29,x30,[sp,#16]",
    "ldp x19,x20,[sp],#32",
    "ret",
]
(a.work / "runner.s").write_text("\n".join(funcs) + "\n")
source = "typedef unsigned long long U;\nextern void run_one(U*,U*,void*,U);\n"
source += (
    f"static U values[3][128]={{"
    + ",".join("{" + ",".join(hex(x) + "ULL" for x in v) + "}" for v in values)
    + "};\n"
)
source += "".join(f"extern void f{i}(void);\n" for i in range(len(words)))
source += "static void* fn[]={" + ",".join(f"f{i}" for i in range(len(words))) + "};\n"
source += (
    "static unsigned widths[]={"
    + ",".join(str(width) for name, width, general in entries)
    + "};\n"
)
source += f"static U hashes[{len(entries)}][3][64][16];\n"
source += r"""
void _start(void) {
 for(unsigned i=0;i<sizeof(widths)/sizeof(unsigned);++i)
  for(unsigned alias=0;alias<3;++alias)for(unsigned control=0;control<64;++control)
   for(unsigned block=0;block<16;++block) {
    U h=14695981039346656037ULL;
    for(unsigned seed=block*8;seed<block*8+8;++seed) {
     U src[8]={0},out[12];unsigned bits=widths[i],vi=bits==16?2:bits==64;
     for(unsigned reg=0;reg<4;++reg)for(unsigned lane=0;lane<128/bits;++lane) {
      U value=values[vi][(seed+lane*17+reg*29)%128];
      src[reg*2+lane/(64/bits)]|=value<<((lane%(64/bits))*bits);
     }
     U fpcr=((U)(control&3)<<22)|((U)((control>>2)&7)<<24)|((U)(control>>5)<<19);
     run_one(src,out,fn[i*3+alias],fpcr);
     for(unsigned j=0;j<12;++j)h=(h^out[j])*1099511628211ULL;
    }
    hashes[i][alias][control][block]=h;
   }
 register U x0 __asm__("x0")=1,x1 __asm__("x1")=(U)hashes,x2 __asm__("x2")=sizeof(hashes),x8 __asm__("x8")=64;
 __asm__ volatile("svc #0" : "+r"(x0) : "r"(x1),"r"(x2),"r"(x8) : "memory");
 x0=0;x8=93;__asm__ volatile("svc #0" : : "r"(x0),"r"(x8) : "memory");__builtin_unreachable();
}
"""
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
assert len(out) == len(entries) * 3 * 64 * 16 * 8
(a.work / "oracle.bin").write_bytes(out)
hashes = iter(struct.unpack("<" + "Q" * (len(out) // 8), out))
lines = [
    "// Generated by tests/antutu-coverage/generate-fp-oracle.py (GNU/LLVM + QEMU).",
    "constexpr uint64_t kAntutuFpValues[3][128] = {",
]
lines += ["{" + ",".join(hex(v) + "ULL" for v in row) + "}," for row in values]
lines += [
    "};",
    "struct AntutuFpOracle { const char* name; unsigned width; bool general; uint32_t code[3]; uint64_t hash[3][64][16]; };",
    "constexpr AntutuFpOracle kAntutuFpOracle[] = {",
]
for i, (name, width, general) in enumerate(entries):
    head = (
        "{"
        + json.dumps(name)
        + f", {width}, "
        + str(general).lower()
        + ", {"
        + ",".join(hex(w) for w in words[3 * i : 3 * i + 3])
        + "}, {"
    )
    blocks = []
    for alias in range(3):
        blocks.append(
            "{"
            + ",".join(
                "{" + ",".join(hex(next(hashes)) + "ULL" for _ in range(16)) + "}"
                for _ in range(64)
            )
            + "}"
        )
    lines.append(head + ",".join(blocks) + "}},")
lines += ["};"]
a.output.write_text("\n".join(lines) + "\n")
report = dict(
    variants=len(entries), encodings=len(words), executions=len(entries) * 3 * 64 * 128
)
(a.work / "report.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report))
