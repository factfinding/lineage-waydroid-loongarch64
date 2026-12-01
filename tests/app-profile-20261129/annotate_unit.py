#!/usr/bin/env python3
"""perf-annotate style listing of one AOT unit: its host LoongArch code with
the samples of each instruction, and its entries (guest offset -> host offset).

Usage: annotate_unit.py AOT_FUNCTIONS.py OBJDUMP_DIR SCRIPT KEY=ARTIFACT.aot UNIT_VADDR [MIN_PERMILLE]
  Lines with fewer than MIN_PERMILLE (default 0: all) of the unit's samples
  are folded, except two lines around hot ones."""
import collections
import os
import re
import subprocess
import sys
import tempfile

tool, objdump_dir, script, spec, unit_arg = sys.argv[1:6]
min_permille = float(sys.argv[6]) if len(sys.argv) > 6 else 0
exec(open(tool).read().split("\ndef main():")[0])
key, path = spec.split("=", 1)
art = Artifact(path)
want = int(unit_arg, 16)
u = next(i for i, x in enumerate(art.units) if x[0] == want)
vaddr, file_offset, code_offset, code_size = art.units[u]
chunk = next(c for c, lst in art.by_chunk.items() if any(x[2] == u for x in lst))
start = art.chunks[chunk][0] + code_offset
end = start + code_size

hits = collections.Counter()
for line in open(script, errors="replace"):
    m = LINE.match(line)
    if not m or key not in m.group(6):
        continue
    o = re.search(r"\+0x([0-9a-f]+)\)?$", m.group(6))
    if o and start <= int(o.group(1), 16) < end:
        hits[int(o.group(1), 16) - start] += 1
total = sum(hits.values())
tmp = tempfile.mkdtemp(prefix="annotate-")
blob = os.path.join(tmp, "u.bin")
open(blob, "wb").write(art.data[start:end])
subprocess.run([objdump_dir + "/llvm-objcopy", "-I", "binary", "-O", "elf64-loongarch", blob,
                blob + ".o"], check=True)
out = subprocess.run([objdump_dir + "/llvm-objdump", "-D", "-j", ".data", "--no-show-raw-insn", blob + ".o"],
                     capture_output=True, text=True, check=True).stdout
lines = []
for line in out.splitlines():
    m = re.match(r"^\s*([0-9a-f]+):\s+(.*)$", line)
    if m:
        lines.append((int(m.group(1), 16), m.group(2).strip()))
entries = {h: f - file_offset for h, f in art.entries.get(u, [])}
print("unit %#x: guest %#x.., host %d 字节（%d 条指令），%d 个采样" % (
    vaddr, vaddr, code_size, len(lines), total))
hot = {i for i, (off, _) in enumerate(lines) if total and 1000 * hits[off] / total >= min_permille}
show = {j for i in hot for j in range(i - 2, i + 3)}
skipped = 0
for i, (off, text) in enumerate(lines):
    if min_permille and i not in show:
        skipped += 1
        continue
    if skipped:
        print("        ...（%d 条）" % skipped)
        skipped = 0
    mark = "  <- guest +%#x" % entries[off] if off in entries else ""
    pct = "%5.1f%%" % (100 * hits[off] / total) if hits[off] else "      "
    print("%s %6x:  %s%s" % (pct, off, text, mark))
if skipped:
    print("        ...（%d 条）" % skipped)
