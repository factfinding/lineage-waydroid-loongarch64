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
p.add_argument("--normal-inputs", action="store_true", help="Exercise LSX fast paths with finite normal vectors and half narrowing")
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
    assert len(v) == 128
    values.append(v)
if a.normal_inputs:
    values = []
    for width, frac, bias in [(32, 23, 127), (64, 52, 1023)]:
        pack = (lambda x: struct.unpack("<I", struct.pack("<f", x))[0]) if width == 32 else (lambda x: struct.unpack("<Q", struct.pack("<d", x))[0])
        magnitudes = [0., .25, .5, .75, 1., 1.25, 1.5, 1.75, 2.5, 3.5, 2.**-14, 65504., 65520., 2.**31, 2.**32, 2.**63]
        row = [pack(x) for x in magnitudes] + [pack(-x) for x in magnitudes]
        rng = random.Random(0x159263 + width)
        for i in range(96):
            exp = bias + rng.randrange(-12, 13)
            mant = rng.getrandbits(frac)
            if i < 16 and width == 32:
                mant = (mant & ~0x1fff) | [0xfff, 0x1000, 0x1001, 0][i % 4]
            row.append((rng.randrange(2) << (width - 1)) | (exp << frac) | mant)
        values.append(row)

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


if a.normal_inputs:
    add("fcvtn_half", 32, "fcvtn v{d}.4h,v{n}.4s")
    add("fcvtn2_half", 32, "fcvtn2 v{d}.8h,v{n}.4s")

for width in [32, 64]:
    elem = "s" if width == 32 else "d"
    for shape in ([elem, "2s", "4s"] if width == 32 else [elem, "2d"]):
        scalar = shape == elem
        dst = (elem + "{d}") if scalar else ("v{d}." + shape)
        n = (elem + "{n}") if scalar else ("v{n}." + shape)
        m = (elem + "{m}") if scalar else ("v{m}." + shape)
        for op in ["fabs", "fneg", "frsqrte"]:
            add(op + "_" + shape, width, f"{op} {dst},{n}")
        if not scalar:
            add("fsqrt_" + shape, width, f"fsqrt {dst},{n}")
        for op in ["fcmeq", "fcmgt", "fcmge"]:
            add(op + "_" + shape, width, f"{op} {dst},{n},{m}")
        for op in ["fcmeq", "fcmgt", "fcmge", "fcmlt", "fcmle"]:
            add(op + "_zero_" + shape, width, f"{op} {dst},{n},#0")
        for op in ["frecps", "frsqrts", "fabd"]:
            add(op + "_" + shape, width, f"{op} {dst},{n},{m}")
        if scalar:
            add("fnmul_" + shape, width, f"fnmul {dst},{n},{m}")
        else:
            for op in [
                "fmla",
                "fmls",
                "faddp",
                "fmax",
                "fmin",
                "fmaxnm",
                "fminnm",
                "fmaxp",
                "fminp",
                "fmaxnmp",
                "fminnmp",
            ]:
                add(op + "_" + shape, width, f"{op} {dst},{n},{m}")
        for op in ["fmul", "fmla", "fmls"]:
            for i in range(128 // width):
                add(
                    op + "_idx_" + shape + "_" + str(i),
                    width,
                    f"{op} {dst},{n},v{{m}}.{elem}[{i}]",
                )
        if not scalar or shape == elem:
            for op in ["scvtf", "ucvtf"]:
                add(op + "_" + shape, width, f"{op} {dst},{n}")
        for rounding in "npmza":
            for sign in "su":
                op = "fcvt" + rounding + sign
                add(op + "_" + shape, width, f"{op} {dst},{n}")
        # FRINT scalar encodings use the FP scalar class, not AdvSIMD scalar.
        for mode in "npmzaix":
            op = "frint" + mode
            add(op + "_" + shape, width, f"{op} {dst},{n}")
    for target in ["w", "x"]:
        for rounding in "npmza":
            for sign in "su":
                op = "fcvt" + rounding + sign
                add(
                    op + "_" + target + "_" + elem,
                    width,
                    f"{op} {target}{{d}},{elem}{{n}}",
                    True,
                )
    add(
        "faddp_scalar_" + elem,
        width,
        f"faddp {elem}{{d}},v{{n}}.{128//width if width==64 else 2}{elem}",
    )
# GPR CRC and upper-half FMOV use the same independent register snapshots.
for op in [
    "crc32b",
    "crc32h",
    "crc32w",
    "crc32x",
    "crc32cb",
    "crc32ch",
    "crc32cw",
    "crc32cx",
]:
    add(op, 64, op + " w{d},w{n}," + ("x" if op.endswith("x") else "w") + "{m}", True)
add("fmov_high_to_x", 64, "fmov x{d},v{n}.d[1]", True)
add("fmov_x_to_high", 64, "fmov v{d}.d[1],x{n}")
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
    f"static U values[2][128]={{"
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
source += f"static U hashes[{len(entries)}][3][16][16];\n"
source += r"""
void _start(void) {
 for(unsigned i=0;i<sizeof(widths)/sizeof(unsigned);++i)
  for(unsigned alias=0;alias<3;++alias)for(unsigned control=0;control<16;++control)
   for(unsigned block=0;block<16;++block) {
    U h=14695981039346656037ULL;
    for(unsigned seed=block*8;seed<block*8+8;++seed) {
     U src[8]={0},out[12];unsigned wide=widths[i]==64;
     for(unsigned reg=0;reg<4;++reg)for(unsigned lane=0;lane<(wide?2:4);++lane) {
      U value=values[wide][(seed+lane*17+reg*29)%128];
      if(wide)src[reg*2+lane]=value;else src[reg*2+lane/2]|=value<<((lane%2)*32);
     }
     U fpcr=((U)(control&3)<<22)|((U)(control>>2)<<24);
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
assert len(out) == len(entries) * 3 * 16 * 16 * 8
(a.work / "oracle.bin").write_bytes(out)
hashes = iter(struct.unpack("<" + "Q" * (len(out) // 8), out))
lines = [
    "// Generated by tests/math-coverage/generate-fp-oracle.py (GNU/LLVM + QEMU).",
    "constexpr uint64_t kMathFpValues[2][128] = {",
]
lines += ["{" + ",".join(hex(v) + "ULL" for v in row) + "}," for row in values]
lines += [
    "};",
    "struct MathFpOracle { const char* name; unsigned width; bool general; uint32_t code[3]; uint64_t hash[3][16][16]; };",
    "constexpr MathFpOracle kMathFpOracle[] = {",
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
                for _ in range(16)
            )
            + "}"
        )
    lines.append(head + ",".join(blocks) + "}},")
lines += ["};"]
text = "\n".join(lines) + "\n"
if a.normal_inputs:
    text = text.replace("MathFp", "LsxNormalFp")
    text = "// Generated with --normal-inputs.\n" + text
a.output.write_text(text)
report = dict(
    variants=len(entries), encodings=len(words), executions=len(entries) * 3 * 16 * 128
)
(a.work / "report.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report))
