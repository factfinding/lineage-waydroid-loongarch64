#!/usr/bin/env python3
"""Read-only: lists the gear-up regions recorded in an app's Berberis
persistent JIT cache (v3 shard catalogs) per source module, as
"file_offset source_size" lines for the compile-time benchmark.
Usage: hot_windows.py PACKAGE OUTDIR"""
import collections
import os
import struct
import sys

SHARD_FORMAT = 0x3348533436414c42
HEADER, ENTRY = 88, 272
ROOT = "/home/noctis/.local/share/waydroid/data/data"

package, outdir = sys.argv[1:3]
d = f"{ROOT}/{package}/code_cache/berberis-la64"
entries = {}
for i in range(64):
    p = f"{d}/v3-{i:02x}.bin"
    if not os.path.exists(p):
        continue
    data = open(p, "rb").read()
    offset = segments = 0
    while offset + HEADER <= len(data) and segments < 64:
        fmt, count, size = struct.unpack_from("<QQQ", data, offset)
        if fmt != SHARD_FORMAT or size < HEADER or offset + size > len(data):
            break
        for j in range(count):
            e = offset + HEADER + j * ENTRY
            key = data[e:e + 32]
            module = data[e + 56:e + 88]
            file_offset, source_size, entry_count = struct.unpack_from("<QQQ", data, e + 120)
            entries[key] = (module, file_offset, source_size, entry_count)
        offset += size
        segments += 1
by_module = collections.defaultdict(set)
for module, file_offset, source_size, entry_count in entries.values():
    by_module[module].add((file_offset, source_size))
os.makedirs(outdir, exist_ok=True)
print(f"{package}: {len(entries)} records, {len(by_module)} modules")
for module, windows in sorted(by_module.items(), key=lambda kv: -len(kv[1])):
    name = module.hex()[:16]
    offsets = sorted(windows)
    sizes = sorted(s for _, s in offsets)
    print(f"  module {name}: {len(offsets)} windows, file offsets 0x{offsets[0][0]:x}..0x{offsets[-1][0]:x}, "
          f"source size median {sizes[len(sizes) // 2]} max {sizes[-1]}")
    with open(f"{outdir}/{package}-{name}.txt", "w") as f:
        for file_offset, source_size in offsets:
            f.write(f"{file_offset:x} {source_size}\n")
