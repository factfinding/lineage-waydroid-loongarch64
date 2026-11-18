#!/usr/bin/env python3
"""Counts A64 FP conversion/rounding forms in an llvm-objdump disassembly,
split by scalar/vector and fixed-point operands."""
import collections
import re
import sys

ops = ("frintn", "frintp", "frintm", "frintz", "frinta", "frintx", "frinti",
       "fcvtzs", "fcvtzu", "scvtf", "ucvtf", "fcvtns", "fcvtnu", "fcvtps", "fcvtpu",
       "fcvtms", "fcvtmu", "fcvtas", "fcvtau", "fcvtl", "fcvtl2", "fcvtn", "fcvtn2", "fcvtxn",
       "fcvt")
pattern = re.compile(r"\t(" + "|".join(ops) + r")\t([^\n]*)")
counts = collections.Counter()
with open(sys.argv[1], errors="replace") as f:
    for line in f:
        m = pattern.search(line)
        if not m:
            continue
        op, args = m.group(1), m.group(2)
        kind = "vec" if re.search(r"\bv\d+\.", args) else "scalar"
        if "#" in args:
            kind += "+fixed"
        elif op == "fcvt":
            regs = re.findall(r"\b([hsd])\d+", args)
            kind = "".join(regs[:2])
        counts[(op, kind)] += 1
for (op, kind), n in sorted(counts.items(), key=lambda kv: -kv[1]):
    print(f"{op:8s} {kind:14s} {n}")
