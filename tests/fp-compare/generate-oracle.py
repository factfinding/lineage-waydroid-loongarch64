#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Independent GNU/LLVM encodings and QEMU AArch64 floating compare oracle."""

import argparse
import json
import os
from pathlib import Path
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
    positive = [
        0,
        1,
        (1 << frac) - 1,
        1 << frac,
        (bias - 1) << frac,
        bias << frac,
        (bias << frac) + 1,
        (bias + 1) << frac,
        inf - 1,
        inf,
        inf + 1,
        inf + (1 << (frac - 1)),
        inf + (1 << (frac - 1)) + 1,
    ]
    values.append(positive + [v | sign for v in positive])
conditions = [
    "eq",
    "ne",
    "cs",
    "cc",
    "mi",
    "pl",
    "vs",
    "vc",
    "hi",
    "ls",
    "ge",
    "lt",
    "gt",
    "le",
    "al",
    "nv",
]
entries, asm = [], []
for width, reg in [(32, "s"), (64, "d")]:
    for signal in (False, True):
        for zero in (False, True):
            mnemonic = "fcmpe" if signal else "fcmp"
            entries.append(
                (width, False, f"{mnemonic}_{reg}_" + ("zero" if zero else "reg"))
            )
            for n, m in [(1, 2), (0, 0), (31, 30)]:
                asm.append(f"{mnemonic} {reg}{n}, " + ("#0.0" if zero else f"{reg}{m}"))
        for cond in conditions:
            for flags in (0, 15):
                mnemonic = "fccmpe" if signal else "fccmp"
                entries.append((width, True, f"{mnemonic}_{reg}_{cond}_{flags}"))
                for n, m in [(1, 2), (0, 0), (31, 30)]:
                    asm.append(f"{mnemonic} {reg}{n}, {reg}{m}, #{flags}, {cond}")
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
# The runner loads only operand registers. It never executes translated code.
runner = [".text"]
for i, w in enumerate(words):
    runner += [f".global f{i}", f"f{i}: .inst 0x{w:08x}", "ret"]
runner += [
    ".global run_one",
    "run_one:",
    "stp x29, x30, [sp, #-16]!",
    "mov x29, sp",
    "msr fpcr, x3",
    "mov x6, #2",
    "movk x6, #0x0800, lsl #16",
    "msr fpsr, x6",
    "msr nzcv, x4",
    "fmov d1, x0",
    "fmov d2, x1",
    "fmov d0, x0",
    "fmov d31, x0",
    "fmov d30, x1",
    "blr x2",
    "mrs x6, nzcv",
    "mrs x7, fpsr",
    "stp x6, x7, [x5]",
    "ldp x29, x30, [sp], #16",
    "ret",
]
(a.work / "runner.s").write_text("\n".join(runner) + "\n")
source = (
    """typedef unsigned long long U;
extern void run_one(U,U,void*,U,U,U*);
static const U values[2][26] = {"""
    + ",".join("{" + ",".join(hex(v) + "ULL" for v in row) + "}" for row in values)
    + """};
"""
    + "".join(f"extern void f{i}(void);\n" for i in range(len(words)))
    + """
static void *fn[] = {"""
    + ",".join(f"f{i}" for i in range(len(words)))
    + """};
static unsigned char bits[] = {"""
    + ",".join(str((width == 64) * 2 + cond) for width, cond, name in entries)
    + """};
static U hashes["""
    + str(len(entries))
    + """];
void _start(void) {
 for (unsigned i=0;i<sizeof(bits);++i) {
  U h=14695981039346656037ULL, out[2];
  for(unsigned alias=0;alias<3;++alias) for(unsigned fz=0;fz<2;++fz)
   for(unsigned l=0;l<26;++l) for(unsigned r=0;r<26;++r) {
    unsigned conditional=bits[i]&1;
    if (conditional && r!=(l*7+3)%26) continue;
    for(unsigned flags=0;flags<(conditional?16:1);++flags) {
     run_one(values[bits[i]>>1][l],values[bits[i]>>1][r],fn[i*3+alias],(U)fz<<24,(U)flags<<28,out);
     h=(h^out[0])*1099511628211ULL; h=(h^out[1])*1099511628211ULL;
    }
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
hashes = struct.unpack("<" + "Q" * len(entries), out)
lines = [
    "// Generated by tests/fp-compare/generate-oracle.py (GNU/LLVM + QEMU).",
    "constexpr uint64_t kCompareValues[2][26] = {",
]
lines += ["{" + ",".join(hex(v) + "ULL" for v in row) + "}," for row in values]
lines += [
    "};",
    "struct CompareOracle { unsigned width; bool conditional; const char* name; uint32_t code[3]; uint64_t hash; };",
    "constexpr CompareOracle kCompareOracle[] = {",
]
for i, (width, cond, name) in enumerate(entries):
    lines.append(
        "{"
        + f"{width}, {str(cond).lower()}, "
        + json.dumps(name)
        + ", {"
        + ",".join(hex(w) for w in words[3 * i : 3 * i + 3])
        + "}, "
        + hex(hashes[i])
        + "ULL},"
    )
lines += ["};"]
a.output.write_text("\n".join(lines) + "\n")
report = dict(
    variants=len(entries),
    encodings=len(words),
    executions=sum(3 * 2 * 26 * (16 if cond else 26) for width, cond, name in entries),
    gnu=run([a.gnu_prefix + "as", "--version"]).decode().splitlines()[0],
    llvm=run(["llvm-mc-20", "--version"]).decode().splitlines()[0],
    qemu=run([a.qemu, "--version"]).decode().splitlines()[0],
)
(a.work / "report.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
