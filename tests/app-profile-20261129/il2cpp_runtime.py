#!/usr/bin/env python3
"""Splits the AOT samples of libil2cpp.so and libunity.so by section (runtime
.text, generated `il2cpp` code, PLT stubs) and names il2cpp runtime functions
through the exported il2cpp_* API wrappers: a wrapper that tail-calls or calls
one function names it "<api>" ("<api>/n" for the n-th call).

Usage: il2cpp_runtime.py AOT_FUNCTIONS.py OBJDUMP SCRIPT BIN_DIR [--threads T]"""
import collections
import re
import subprocess
import sys

tool, objdump, script, bindir = sys.argv[1:5]
threads = set(sys.argv[sys.argv.index("--threads") + 1].split(",")) if "--threads" in sys.argv else None
src = open(tool).read().split("\ndef main():")[0]
exec(src)

LIBS = {"8cdc4de0b330": "libil2cpp.so", "5eb513396a8f": "libunity.so"}
arts = {k: Artifact("%s/%s.index" % (bindir, k)) for k in LIBS}
elfs = {k: Elf("%s/%s" % (bindir, v)) for k, v in LIBS.items()}


def section_ranges(path):
    out = subprocess.run(["readelf", "-SW", path], capture_output=True, text=True).stdout
    ranges = []
    for line in out.splitlines():
        m = re.match(r"\s*\[\s*\d+\]\s+(\S+)\s+\S+\s+([0-9a-f]+)\s+[0-9a-f]+\s+([0-9a-f]+)", line)
        if m and m.group(1) in (".text", "il2cpp", ".plt"):
            ranges.append((int(m.group(2), 16), int(m.group(2), 16) + int(m.group(3), 16), m.group(1)))
    return ranges


ranges = {k: section_ranges("%s/%s" % (bindir, v)) for k, v in LIBS.items()}

# Name runtime functions after the il2cpp_* wrappers that call them.
names = collections.defaultdict(list)
lib = "%s/libil2cpp.so" % bindir
exports = [s for s in elfs["8cdc4de0b330"].symbols if s[2].startswith("il2cpp_")]
for start, size, name in exports:
    out = subprocess.run([objdump, "-d", "--no-show-raw-insn", "--start-address=%#x" % start,
                          "--stop-address=%#x" % (start + max(size, 4)), lib],
                         capture_output=True, text=True).stdout
    targets = [int(t, 16) for t in re.findall(r"\b(?:bl|b)\s+0x([0-9a-f]+)", out)]
    targets = [t for t in targets if not (start <= t < start + max(size, 4))]
    for i, t in enumerate(targets[:3]):
        names[t].append(name if len(targets) == 1 else "%s/%d" % (name, i + 1))

per_section = collections.Counter()
per_func = collections.Counter()
total = 0
for line in open(script, errors="replace"):
    m = LINE.match(line)
    if not m:
        continue
    comm = m.group(1).strip()
    if threads and comm not in threads:
        continue
    total += 1
    dm = re.match(r"^(.*?)(?:\+0x([0-9a-f]+))?$", m.group(6))
    path, off = dm.group(1), dm.group(2)
    if not path.endswith(".aot") or off is None:
        continue
    key = path.rsplit("/", 1)[-1][:12]
    if key not in arts:
        continue
    g = arts[key].guest(int(off, 16))
    if not g:
        continue
    sec = next((n for a, b, n in ranges[key] if a <= g[1] < b), "other")
    per_section[(LIBS[key], sec)] += 1
    if key == "8cdc4de0b330" and sec == ".text":
        per_func[elfs[key].function(g[1], g[0])] += 1

print("采样 %d 个（%s）" % (total, ",".join(sorted(threads)) if threads else "全部线程"))
for (l, s), n in sorted(per_section.items(), key=lambda kv: -kv[1]):
    print("  %-14s %-8s %6.2f%%" % (l, s, 100 * n / total))
print("\n== il2cpp 运行时（libil2cpp .text）热点")
for f, n in per_func.most_common(30):
    label = elfs["8cdc4de0b330"].symbol(f) or ", ".join(sorted(set(names.get(f, [])))[:3])
    print("  %6.2f%%  %#10x  %s" % (100 * n / total, f, label[:110]))
