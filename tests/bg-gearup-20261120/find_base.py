#!/usr/bin/env python3
"""Read-only: finds the load base of an ARM64 library in a (dead) process from
its Berberis perf map (hot region guest PCs) and the gear-up windows of the
app's JIT cache (file offsets), then dumps the guest code around a PC.
Usage: find_base.py PERF_MAP LIB WINDOW_LIST LIB_NAME PC [OUT]"""
import struct
import sys

perf_map, lib, windows, name, pc = sys.argv[1:6]
out = sys.argv[6] if len(sys.argv) > 6 else None
pc = int(pc, 16)
data = open(lib, "rb").read()
phoff, = struct.unpack_from("<Q", data, 0x20)
phnum, = struct.unpack_from("<H", data, 0x38)
segments = []
for i in range(phnum):
    p_type, p_flags, p_offset, p_vaddr, _, p_filesz = struct.unpack_from("<IIQQQQ", data, phoff + i * 56)
    if p_type == 1 and p_flags & 1:
        segments.append((p_offset, p_vaddr, p_filesz))


def vaddr(offset):
    for o, v, n in segments:
        if o <= offset < o + n:
            return offset - o + v
    return None


def file_offset(va):
    for o, v, n in segments:
        if v <= va < v + n:
            return va - v + o
    return None


vaddrs = set()
for line in open(windows):
    o = int(line.split()[0], 16)
    v = vaddr(o)
    if v is not None:
        vaddrs.add(v)
hot = []
for line in open(perf_map, errors="replace"):
    p = line.split()
    if len(p) >= 3 and (name + "_hot_la64_0x") in p[2]:
        hot.append(int(p[2].split("_0x")[-1].split("+")[0], 16))
print(f"{len(hot)} hot regions of {name}, {len(vaddrs)} cached windows")
candidates = None
for h in hot[:400]:
    here = {h - v for v in vaddrs}
    candidates = here if candidates is None else candidates & here
    if candidates is not None and len(candidates) <= 1:
        break
print("base candidates:", [hex(c) for c in sorted(candidates or [])][:5])
if candidates and len(candidates) == 1:
    base = candidates.pop()
    va = pc - base
    off = file_offset(va)
    print(f"pc 0x{pc:x} = base 0x{base:x} + vaddr 0x{va:x}, file offset 0x{off:x}")
    if out:
        start = off - 0x80
        open(out, "wb").write(data[start:start + 0x100])
        print(f"dumped file bytes 0x{start:x}..0x{start + 0x100:x} (guest 0x{pc - 0x80:x}) to {out}")
