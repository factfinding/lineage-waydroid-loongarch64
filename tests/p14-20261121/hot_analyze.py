#!/usr/bin/env python3
"""Second-tier P1.4 analysis (dev box): attribute the perf samples of a
p14-hot.py capture to JIT regions or AOT units and write annotated LoongArch
disassembly of the hottest ones (llvm-objcopy/llvm-objdump 20).

usage: hot_analyze.py CAPTURE_DIR STORE_DIR [TOP]
writes CAPTURE_DIR/hot-*.txt and prints the sample shares."""
import collections
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

cap, store = sys.argv[1], sys.argv[2]
top = int(sys.argv[3]) if len(sys.argv) > 3 else 3
regions = json.load(open(cap + "/regions.json"))["regions"]
blob = open(cap + "/code.bin", "rb").read()

# AOT units: map host addresses of each mapped artifact to (guest vaddr, unit code range).
UNIT = struct.Struct("<6Q8I32s")
units = []  # (host_start, host_end, guest_vaddr, guest_size, region)
for r in regions:
    if not r["name"].startswith("aot:"):
        continue
    name, map_offset = r["name"][4:].split("@")
    data = open(os.path.join(store, name), "rb").read()
    index_offset, count, chunks_offset = struct.unpack_from("<QQQ", data, 16)
    chunk_offsets = [struct.unpack_from("<Q", data, chunks_offset + 32 * i)[0]
                     for i in range(struct.unpack_from("<Q", data, 40)[0])]
    for i in range(count):
        u = UNIT.unpack_from(data, index_offset + i * UNIT.size)
        vaddr, chunk, guest_size, code_offset, code_size = u[1], u[5], u[7], u[8], u[9]
        start = r["start"] + chunk_offsets[chunk] + code_offset - int(map_offset, 16)
        if r["start"] <= start < r["start"] + r["size"]:
            units.append((start, start + code_size, vaddr, guest_size, r))
units.sort()

samples = collections.Counter()
for line in open(cap + "/samples.txt"):
    parts = line.split()
    if parts:
        samples[int(parts[0], 16)] += 1
total = sum(samples.values())


def owner(ip):
    for u in units:
        if u[0] <= ip < u[1]:
            return ("aot unit 0x%x+%d" % (u[2], u[3]), u[0], u[1] - u[0], u[4])
    for r in regions:
        if not r["name"].startswith("aot:") and r["start"] <= ip < r["start"] + r["size"]:
            return (r["name"], r["start"], r["size"], r)
    return None


shares = collections.Counter()
where = {}
for ip, n in samples.items():
    o = owner(ip)
    key = o[0] if o else "other"
    shares[key] += n
    if o:
        where[key] = o
for key, n in shares.most_common(10):
    print("%5.1f%%  %s" % (100.0 * n / total, key[:100]))


def disassemble(start, size, region):
    offset = region["offset"] + start - region["start"]
    code = blob[offset:offset + size]
    with tempfile.TemporaryDirectory() as d:
        open(d + "/code.bin", "wb").write(code)
        subprocess.run(["llvm-objcopy-20", "-I", "binary", "-O", "elf64-loongarch",
                        "--rename-section", ".data=.text,code", d + "/code.bin", d + "/code.o"],
                       check=True)
        text = subprocess.run(["llvm-objdump-20", "-d", "--no-show-raw-insn", d + "/code.o"],
                              capture_output=True, text=True, check=True).stdout
    lines = []
    for line in text.splitlines():
        m = re.match(r"\s*([0-9a-f]+):\s+(.*)", line)
        if m:
            at = start + int(m.group(1), 16)
            lines.append("%5d  %6x  %s" % (samples.get(at, 0), at - start, m.group(2)))
    return lines


for rank, (key, n) in enumerate(shares.most_common(top)):
    if key not in where:
        continue
    name, start, size, region = where[key]
    path = "%s/hot-%d.txt" % (cap, rank)
    with open(path, "w") as f:
        f.write("%s: %d samples (%.1f%%), %d bytes\n" % (name, n, 100.0 * n / total, size))
        f.write("\n".join(disassemble(start, size, region)) + "\n")
    print("wrote", path)
