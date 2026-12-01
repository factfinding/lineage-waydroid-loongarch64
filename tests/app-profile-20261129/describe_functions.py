#!/usr/bin/env python3
"""Describes guest functions that have no symbol: their size, the strings they
address (ADRP+ADD/LDR into read-only data), the imported functions they call
(through the PLT) and the named functions they call or branch to.

Usage: describe_functions.py OBJDUMP LIB ADDR [ADDR...]"""
import bisect
import re
import struct
import subprocess
import sys

objdump, lib = sys.argv[1], sys.argv[2]
addrs = [int(a, 16) for a in sys.argv[3:]]
data = open(lib, "rb").read()

e_phoff, = struct.unpack_from("<Q", data, 0x20)
e_phentsize, e_phnum = struct.unpack_from("<HH", data, 0x36)
loads = []
for i in range(e_phnum):
    p_type, p_flags, p_offset, p_vaddr, p_paddr, p_filesz, p_memsz, p_align = struct.unpack_from(
        "<IIQQQQQQ", data, e_phoff + i * e_phentsize)
    if p_type == 1:
        loads.append((p_vaddr, p_offset, p_filesz))


def read_string(vaddr):
    for v, off, size in loads:
        if v <= vaddr < v + size:
            o = off + vaddr - v
            end = data.find(b"\0", o, o + 200)
            if end < 0:
                return None
            s = data[o:end]
            if len(s) >= 4 and all(32 <= b < 127 for b in s):
                return s.decode()
            return None
    return None


# Function bounds from .eh_frame_hdr.
e_shoff, = struct.unpack_from("<Q", data, 0x28)
e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", data, 0x3a)
secs = [struct.unpack_from("<IIQQQQIIQQ", data, e_shoff + i * e_shentsize) for i in range(e_shnum)]
shstr = secs[e_shstrndx]
name = lambda s: data[shstr[4] + s[0]:data.index(b"\0", shstr[4] + s[0])].decode()
sections = {name(s): s for s in secs}
hdr = sections[".eh_frame_hdr"]
haddr, hoff = hdr[3], hdr[4]
count, = struct.unpack_from("<I", data, hoff + 8)
fdes = []
for i in range(count):
    loc, fde = struct.unpack_from("<ii", data, hoff + 12 + 8 * i)
    pc_range, = struct.unpack_from("<I", data, hoff + fde + 12)
    fdes.append((haddr + loc, haddr + loc + pc_range))
fdes.sort()
fstarts = [f[0] for f in fdes]


def bounds(a):
    i = bisect.bisect_right(fstarts, a) - 1
    if i >= 0 and fdes[i][0] <= a < fdes[i][1]:
        return fdes[i]
    j = bisect.bisect_right(fstarts, a)
    return a, min(fstarts[j] if j < len(fstarts) else a + 0x400, a + 0x400)


ADRP = re.compile(r"adrp\s+(x\d+), 0x([0-9a-f]+)")
ADD = re.compile(r"add\s+(x\d+), (x\d+), #0x([0-9a-f]+)")
LDR = re.compile(r"ldr\s+(x\d+), \[(x\d+), #0x([0-9a-f]+)\]")
CALL = re.compile(r"\b(bl|b)\s+0x([0-9a-f]+)(?: <([^>]+)>)?")
for a in addrs:
    start, end = bounds(a)
    out = subprocess.run([objdump, "-d", "--no-show-raw-insn", "--start-address=%#x" % start,
                          "--stop-address=%#x" % end, lib], capture_output=True, text=True).stdout
    pages = {}
    strings, calls, local = [], {}, 0
    insns = 0
    for line in out.splitlines():
        if not re.match(r"^\s+[0-9a-f]+:", line):
            continue
        insns += 1
        m = ADRP.search(line)
        if m:
            pages[m.group(1)] = int(m.group(2), 16)
            continue
        m = ADD.search(line) or LDR.search(line)
        if m and m.group(2) in pages:
            s = read_string(pages[m.group(2)] + int(m.group(3), 16))
            if s and s not in strings:
                strings.append(s)
            continue
        m = CALL.search(line)
        if m:
            target = int(m.group(2), 16)
            if start <= target < end:
                continue
            label = m.group(3) or ""
            label = re.sub(r"\+0x[0-9a-f]+$", "", label)
            if m.group(1) == "bl":
                calls[label or "%#x" % target] = calls.get(label or "%#x" % target, 0) + 1
    named = sorted(((n, k) for k, n in calls.items() if not k.startswith("0x")), reverse=True)
    print("== %#x  [%#x, %#x) %d 条指令，调用 %d 个函数（%d 个有名字）" % (
        a, start, end, insns, len(calls), len(named)))
    if named:
        print("   调用：" + ", ".join("%s×%d" % (k, n) for n, k in named[:12]))
    if strings:
        print("   字符串：" + " | ".join(s[:70] for s in strings[:14]))
