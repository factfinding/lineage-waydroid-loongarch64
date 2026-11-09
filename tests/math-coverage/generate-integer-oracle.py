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


# Full legal integer forms behind the 22:08 fallback profile.
for size, shape in enumerate("bhsd"):
    for q in (0, 1):
        if size == 3 and not q:
            continue
        v = f"{(16 if q else 8)>>size}{shape}"
        for op in ["abs", "cmlt", "cmle", "cmge", "cmgt"]:
            add(
                "Plain",
                op + "_" + v,
                [f"{op} v{{d}}.{v},v{{n}}.{v}" + (",#0" if op != "abs" else "")],
            )
        for op in ["cmgt", "cmge", "cmtst", "sqshl", "uqshl", "sshl"]:
            add("Plain", op + "_reg_" + v, [f"{op} v{{d}}.{v},v{{n}}.{v},v{{m}}.{v}"])
        if size < 3:
            for op in [
                "smin",
                "smax",
                "umin",
                "umax",
                "sminp",
                "smaxp",
                "uminp",
                "umaxp",
            ]:
                add("Plain", op + "_" + v, [f"{op} v{{d}}.{v},v{{n}}.{v},v{{m}}.{v}"])
            if size < 2 or q:
                for op in ["sminv", "smaxv", "uminv", "umaxv"]:
                    add("Plain", op + "_" + v, [f"{op} {shape}{{d}},v{{n}}.{v}"])
            suffix = "2" if q else ""
            dest = f'{8>>size}{"hsd"[size]}'
            add(
                "Plain",
                "sshll" + suffix + "_" + v,
                [
                    f"sshll{suffix} v{{d}}.{dest},v{{n}}.{v},#{shift}"
                    for shift in range(8 << size)
                ],
            )
            add(
                "Plain",
                "shll" + suffix + "_" + v,
                [f"shll{suffix} v{{d}}.{dest},v{{n}}.{v},#{8<<size}"],
            )
            for op in ["addhn", "subhn", "raddhn", "rsubhn"]:
                add(
                    "Plain",
                    op + suffix + "_" + v,
                    [f"{op}{suffix} v{{d}}.{v},v{{n}}.{dest},v{{m}}.{dest}"],
                )
            add(
                "Plain",
                "uadalp_" + v,
                [f'uadalp v{{d}}.{(8 if q else 4)>>size}{"hsd"[size]},v{{n}}.{v}'],
            )
        if size in (1, 2):
            for op in ["mla", "mls", "sqdmulh"]:
                add(
                    "Plain",
                    op + "_idx_" + v,
                    [
                        f"{op} v{{d}}.{v},v{{n}}.{v},v{{m}}.{shape}[{i}]"
                        for i in range(16 >> size)
                    ],
                )
            add("Plain", "sqdmulh_" + v, [f"sqdmulh v{{d}}.{v},v{{n}}.{v},v{{m}}.{v}"])
        for count in (3, 4):
            regs = ",".join("v{r" + str(i) + "}." + v for i in range(count))
            for op in ["ld", "st"]:
                add(
                    "Memory",
                    f"{op}{count}_" + v,
                    [
                        f"{op}{count} {{{{{regs}}}}},[{{base}}]{post}"
                        for post in ["", f",#{count*(16 if q else 8)}", ",x9"]
                    ],
                )
    for count in range(1, 5):
        regs = ",".join("v{r" + str(i) + "}." + shape for i in range(count))
        add(
            "Memory",
            f"LD{count}_lane_" + shape,
            [
                f"ld{count} {{{{{regs}}}}}[{i}],[{{base}}]{post}"
                for i in range(16 >> size)
                for post in ["", f",#{count<<size}", ",x9"]
            ],
        )
    if size < 3:
        for q in (0, 1):
            if size == 2 and not q:
                continue
            add(
                "Umov",
                "smov_" + shape + str(q),
                [
                    f'smov {"x" if q else "w"}{{d}},v{{n}}.{shape}[{i}]'
                    for i in range(16 >> size)
                ],
            )
for q in (0, 1):
    for count in range(1, 5):
        regs = ",".join("v{r" + str(i) + "}.16b" for i in range(count))
        add(
            "Plain",
            f"tbl_{q}_{count}",
            [f"tbl v{{d}}.{16 if q else 8}b,{{{{{regs}}}}},v{{m}}.{16 if q else 8}b"],
        )
    for elem in ["h", "s"]:
        v = f'{(8 if q else 4) if elem=="h" else (4 if q else 2)}{elem}'
        for op in ["orr", "bic"]:
            add(
                "Plain",
                op + "_imm_" + v,
                [
                    f"{op} v{{d}}.{v},#{value},lsl #{shift}"
                    for value in [0, 1, 0x55, 0x80, 0xFF]
                    for shift in range(0, 16 if elem == "h" else 32, 8)
                ],
            )
add("Plain", "addp_scalar", ["addp d{d},v{n}.2d"])
add("Plain", "shl_scalar", [f"shl d{{d}},d{{n}},#{shift}" for shift in range(64)])
for op in ["abs", "cmlt", "cmle", "cmgt", "cmge"]:
    add(
        "Plain",
        op + "_scalar",
        [f"{op} d{{d}},d{{n}}" + (",#0" if op != "abs" else "")],
    )
for op in ["sqshl", "uqshl", "sshl", "cmgt", "cmge", "cmtst"]:
    add("Plain", op + "_scalar", [f"{op} d{{d}},d{{n}},d{{m}}"])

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
            if variant.startswith("tbl "):
                values.update({f"r{i}": (n + i) & 31 for i in range(4)})
            line = variant.format(**values)
            if line.startswith("ins "):
                line = line.replace("w31", "wzr").replace("x31", "xzr")
            if group == "Umov":
                line = line.replace("w31,", "wzr,").replace("x31,", "xzr,")
            asm.append(line)
        entries.append((group, name))
(a.work / "instructions.s").write_text(
    ".arch armv8-a+crypto\n.text\n" + "\n".join(asm) + "\n"
)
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
for seed in range(8):
    x = 0xA1DDEB135799CAFE ^ (seed * 0x12345)
    v = []
    for i in range(64):
        x ^= (x << 13) & mask
        x ^= x >> 7
        x ^= (x << 17) & mask
        v.append((x & mask) if seed >= 2 else (0 if seed == 0 else mask))
    if seed == 4:
        v = [0x8080808080808080] * 64
    if seed == 5:
        v = [0x8000800080008000] * 64
    if seed == 6:
        v = [0x8000000080000000] * 64
    if seed == 7:
        v = [0x8000000000000000 if i % 2 else 0x7FFFFFFFFFFFFFFF for i in range(64)]
    vectors.append(v)
funcs = [".text"]
for i, w in enumerate(words):
    funcs += [f".global f{i}", f"f{i}:"]
    if (w & 0xFFE0FC00) == 0x4E001C00:
        funcs += ["mov x1, #0x3344"]
    funcs += [f".inst 0x{w:08x}", "ret"]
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
static U vec[8][64] = {"""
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
  for(unsigned alias=0;alias<3;++alias) for(unsigned seed=0;seed<8;++seed) {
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
    "// Generated by tests/math-coverage/generate-integer-oracle.py (GNU/LLVM + QEMU).",
    "enum class MathIntegerGroup { kPlain, kUmov, kMemory };",
    "struct MathIntegerOracle { const char* name; MathIntegerGroup group; uint32_t code[3]; uint64_t hash; };",
    "constexpr uint64_t kMathIntegerVectors[8][64] = {",
]
lines += ["{" + ",".join(hex(v) + "ULL" for v in row) + "}," for row in vectors]
lines += ["};", "constexpr MathIntegerOracle kMathIntegerOracle[] = {"]
for i, (group, name) in enumerate(entries):
    lines += [
        "{"
        + json.dumps(name)
        + f", MathIntegerGroup::k{group}, "
        + "{"
        + ",".join(hex(w) for w in words[3 * i : 3 * i + 3])
        + "}, "
        + hex(hashes[i])
        + "ULL},"
    ]
lines += ["};", f"constexpr unsigned kMathIntegerFamilyCount = {len(specs)};"]
a.output.write_text("\n".join(lines) + "\n")
report = dict(
    families=len(specs),
    variants=len(entries),
    encodings=len(words),
    executions=len(entries) * 24,
    gnu=run([gnu + "as", "--version"]).decode().splitlines()[0],
    llvm=run(["llvm-mc-20", "--version"]).decode().splitlines()[0],
    qemu=run([qemu, "--version"]).decode().splitlines()[0],
)
(a.work / "report.json").write_text(json.dumps(report, indent=2) + "\n")
print(json.dumps(report, indent=2))
