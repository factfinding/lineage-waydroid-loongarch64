#!/usr/bin/env python3
"""Read-only: compares two version 2 AOT artifacts of the same source unit by
unit (format.h: Header, Unit). Prints sizes, units, entries, total unit code
bytes and how many units differ in code (same file offset, other code hash).

usage: aot_compare.py OLD.aot NEW.aot"""
import struct
import sys

HEADER = struct.Struct("<8Q32s32s32s")
UNIT = struct.Struct("<6Q8I32s")


def load(path):
    data = open(path, "rb").read()
    (magic, file_bytes, index_offset, units, chunks_offset, chunks, source_bytes,
     entries, _, _, _) = HEADER.unpack_from(data, 0)
    table = {}
    for i in range(units):
        u = UNIT.unpack_from(data, index_offset + i * UNIT.size)
        file_offset, code_size, code_hash = u[0], u[9], u[14]
        table[file_offset] = (code_size, code_hash)
    return {"magic": magic, "file_bytes": len(data), "units": units, "entries": entries,
            "chunks": chunks, "code": sum(c for c, _ in table.values()), "table": table}


old, new = load(sys.argv[1]), load(sys.argv[2])
for key in ("file_bytes", "units", "entries", "chunks", "code"):
    a, b = old[key], new[key]
    change = "%+.4f%%" % ((b - a) * 100.0 / a) if a else "n/a"
    print("%-10s %14d %14d %+12d  %s" % (key, a, b, b - a, change))
only_old = old["table"].keys() - new["table"].keys()
only_new = new["table"].keys() - old["table"].keys()
common = old["table"].keys() & new["table"].keys()
# The code hash covers patched PC-relative binding displacements, so a unit
# that changes size changes the hashes of the units after it in its chunk:
# compare code sizes.
delta = {k: new["table"][k][0] - old["table"][k][0] for k in common}
grew = [k for k in common if delta[k] > 0]
shrank = [k for k in common if delta[k] < 0]
same_size_hash = sum(1 for k in common
                     if not delta[k] and old["table"][k][1] != new["table"][k][1])
print("units only in old %d, only in new %d, common %d" % (len(only_old), len(only_new),
                                                           len(common)))
print("size grew %d (%+d bytes), shrank %d (%+d bytes); same size, other hash %d" %
      (len(grew), sum(delta[k] for k in grew), len(shrank), sum(delta[k] for k in shrank),
       same_size_hash))
if grew:
    sizes = sorted(delta[k] for k in grew)
    print("growth per unit: min %d, median %d, max %d bytes" %
          (sizes[0], sizes[len(sizes) // 2], sizes[-1]))
