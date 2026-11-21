#!/usr/bin/env python3
"""Read-only: every function of an ARM64 ELF library, bounded by consecutive
.eh_frame_hdr entries (the last one by the end of its executable segment),
largest first, as "hex-file-offset size" lines for BERBERIS_COMPILE_BENCH
lists (sizes capped at 128 KiB like function-level units).
Usage: eh_functions.py LIB OUT_ALL [TOP OUT_TOP OUT_REST]"""
import struct
import sys

lib, out = sys.argv[1], sys.argv[2]
data = open(lib, "rb").read()
phoff, = struct.unpack_from("<Q", data, 0x20)
phnum, = struct.unpack_from("<H", data, 0x38)
eh = None
segments = []
for i in range(phnum):
    p_type, p_flags, p_offset, p_vaddr, _, p_filesz, _ = struct.unpack_from("<IIQQQQQ", data, phoff + i * 56)
    if p_type == 0x6474e550:
        eh = (p_offset, p_vaddr)
    if p_type == 1 and p_flags & 1:
        segments.append((p_offset, p_vaddr, p_filesz))
assert eh, "no PT_GNU_EH_FRAME"
off, vaddr = eh
version, ptr_enc, count_enc, table_enc = data[off:off + 4]
assert version == 1 and table_enc == 0x3b, (version, hex(table_enc))
pos = off + 4
pos += 4  # eh_frame_ptr (sdata4 pcrel)
count, = struct.unpack_from("<i", data, pos)
pos += 4
starts = sorted({vaddr + struct.unpack_from("<i", data, pos + 8 * i)[0] for i in range(count)})


def file_offset(address):
    for o, v, s in segments:
        if v <= address < v + s:
            return o + address - v, v + s
    return None, None


functions = []
for i, start in enumerate(starts):
    offset, segment_end = file_offset(start)
    if offset is None:
        continue
    end = starts[i + 1] if i + 1 < len(starts) else segment_end
    end = min(end, segment_end)
    size = min(end - start, 128 * 1024) & ~3
    if size:
        functions.append((size, offset))
functions.sort(reverse=True)


def write(path, rows):
    with open(path, "w") as f:
        for size, offset in rows:
            f.write("%x %d\n" % (offset, size))


write(out, functions)
total = sum(s for s, _ in functions)
print("%d functions, %d bytes; largest: %s" % (len(functions), total,
      ", ".join("%d" % s for s, _ in functions[:10])))
if len(sys.argv) > 5:
    top = int(sys.argv[3])
    write(sys.argv[4], functions[:top])
    write(sys.argv[5], functions[top:])
    print("top %d: %d bytes, rest %d: %d bytes" % (top, sum(s for s, _ in functions[:top]),
          len(functions) - top, sum(s for s, _ in functions[top:])))
