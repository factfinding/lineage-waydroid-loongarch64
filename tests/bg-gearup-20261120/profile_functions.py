#!/usr/bin/env python3
"""Read-only: the functions (bounded by consecutive .eh_frame_hdr entries)
that contain the JIT region starts of one library in a perf map, by tier.
Usage: profile_functions.py LIB PERF_MAP LIB_NAME LOAD_BASE"""
import bisect
import collections
import struct
import sys

lib, perf_map, name, load_base = sys.argv[1], sys.argv[2], sys.argv[3], int(sys.argv[4], 16)
data = open(lib, "rb").read()
phoff, = struct.unpack_from("<Q", data, 0x20)
phnum, = struct.unpack_from("<H", data, 0x38)
eh = None
exec_end = 0
for i in range(phnum):
    p_type, p_flags, p_offset, p_vaddr, _, p_filesz, p_memsz = struct.unpack_from("<IIQQQQQ", data, phoff + i * 56)
    if p_type == 0x6474e550:
        eh = (p_offset, p_vaddr)
    if p_type == 1 and p_flags & 1:
        exec_end = max(exec_end, p_vaddr + p_filesz)
off, va = eh
count, = struct.unpack_from("<I", data, off + 8)
functions = sorted(va + struct.unpack_from("<i", data, off + 12 + i * 8)[0] for i in range(count))
size_of = {f: (functions[i + 1] if i + 1 < len(functions) else exec_end) - f for i, f in enumerate(functions)}
by_tier = collections.defaultdict(set)
for line in open(perf_map, errors="replace"):
    p = line.split()
    if len(p) >= 3 and (name + "_") in p[2] and "_0x" in p[2]:
        tier = p[2].split(name + "_")[1].split("_la64")[0]
        pc = int(p[2].split("_0x")[-1].split("+")[0], 16) - load_base
        i = bisect.bisect_right(functions, pc) - 1
        if i >= 0:
            by_tier[tier].add(functions[i])
every = set().union(*by_tier.values())
total_code = exec_end - functions[0]
for tier, fs in sorted(by_tier.items()) + [("any", every)]:
    b = sum(size_of[f] for f in fs)
    sizes = sorted(size_of[f] for f in fs)
    print(f"{tier:9s} {len(fs):7d} functions, {b / 2**20:6.1f} MiB "
          f"({b / total_code:.1%} of {total_code / 2**20:.0f} MiB), median {sizes[len(sizes) // 2]} B, "
          f"p99 {sizes[int(len(sizes) * 0.99)]} B, max {sizes[-1]} B")
