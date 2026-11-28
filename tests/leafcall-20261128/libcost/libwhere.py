#!/usr/bin/env python3
"""Second pass over a p14-prof.py capture (dev box, from ~/aosp-la64):
host functions behind the samples in libberberis_arm64.so and the proxy
libraries, and for AOT units the guest function each unit belongs to, with
the instruction classes of p14-overhead.py.
usage: libwhere.py CAPTURE STORE GUEST_LIB_DIR [TOP]"""
import bisect
import collections
import os
import subprocess
import sys

capture, store, guest_dir = sys.argv[1:4]
top = int(sys.argv[4]) if len(sys.argv) > 4 else 12
O = "lineage-waydroid-23.2/out/target/product/waydroid_loongarch64"
src = open("lineage-waydroid-loongarch64/tests/loop-inv-20261128/p14-overhead.py").read()
src = src[:src.index('print("%-30s %8s %7s  "')]
g = {"__name__": "p14overhead"}
sys.argv = ["p14-overhead.py", "insnmix"]
exec(compile(src, "p14-overhead.py", "exec"), g)

maps = []
for line in open(capture + "/maps.txt"):
    f = line.split()
    if len(f) >= 6 and "x" in f[1]:
        lo, hi = (int(x, 16) for x in f[0].split("-"))
        maps.append((lo, hi, int(f[2], 16), f[5]))
maps.sort()
starts = [m[0] for m in maps]


def mapping(ip):
    i = bisect.bisect_right(starts, ip) - 1
    return maps[i] if i >= 0 and ip < maps[i][1] else None


def symbol_file(lib):
    sym = O + "/symbols/system/lib64/" + os.path.basename(lib)
    return sym if os.path.exists(sym) else O + "/system/lib64/" + os.path.basename(lib)


def loads(path):
    out = []
    for line in subprocess.run(["llvm-readelf-20", "-lW", path], capture_output=True,
                               text=True).stdout.splitlines():
        f = line.split()
        if f and f[0] == "LOAD":
            out.append((int(f[1], 16), int(f[2], 16), int(f[4], 16)))
    return out


# Host libraries: file offset -> virtual address through the PT_LOAD headers.
samples = [int(l.split()[0], 16) for l in open(capture + "/samples.txt") if l.strip()]
total = len(samples)
host = collections.defaultdict(collections.Counter)
segments = {}
for ip in samples:
    m = mapping(ip)
    if m and m[3].endswith(("libberberis_arm64.so", "libberberis_proxy_libc.so")):
        if m[3] not in segments:
            segments[m[3]] = loads(symbol_file(m[3]))
        off = ip - m[0] + m[2]
        vaddr = off
        for p_offset, p_vaddr, p_filesz in segments[m[3]]:
            if p_offset <= off < p_offset + p_filesz:
                vaddr = off - p_offset + p_vaddr
        host[m[3]][vaddr] += 1
for lib, offsets in host.items():
    sym = symbol_file(lib)
    addrs = sorted(offsets)
    out = subprocess.run(["llvm-symbolizer-20", "--obj=" + sym, "--functions=short",
                          "--no-inlines", "--demangle"] + ["0x%x" % a for a in addrs],
                         capture_output=True, text=True).stdout.split("\n\n")
    funcs = collections.Counter()
    for a, block in zip(addrs, out):
        name = block.strip().split("\n")[0] if block.strip() else "?"
        funcs[name[:90]] += offsets[a]
    print("%s: %.1f%% of all samples" % (os.path.basename(lib), 100.0 * sum(offsets.values()) / total))
    for name, n in funcs.most_common(top):
        print("  %5.1f%%  %s" % (100.0 * n / total, name))

# AOT units: guest function by the unit's guest offset.
spans = g["spans_of"](capture, store)
sstarts = [s[0] for s in spans]
per_unit, per_ip = collections.Counter(), collections.Counter()
for ip in samples:
    i = bisect.bisect_right(sstarts, ip) - 1
    if i >= 0 and ip < spans[i][1] and spans[i][3].startswith("aot"):
        per_unit[i] += 1
        per_ip[ip] += 1
if not per_unit:
    sys.exit(0)
guest_syms = {}
for lib in ("libm.so", "libc.so"):
    path = os.path.join(guest_dir, lib)
    text = subprocess.run(["llvm-nm-20", "--defined-only", "-n", path], capture_output=True,
                          text=True).stdout
    text += subprocess.run(["llvm-nm-20", "-D", "--defined-only", "-n", path],
                           capture_output=True, text=True).stdout
    entries = sorted({(int(f[0], 16), f[2]) for f in (l.split() for l in text.splitlines())
                      if len(f) == 3 and f[1] in "tTwW"})
    guest_syms[lib] = entries
blob = open(capture + "/code.bin", "rb").read()
by_func = collections.Counter()
classes = collections.defaultdict(collections.Counter)
for i, n in per_unit.items():
    start, end, r, label = spans[i]
    guest = int(label.split()[2].split("+")[0], 16)
    entries = guest_syms["libm.so"]
    k = bisect.bisect_right([e[0] for e in entries], guest) - 1
    func = "%s+0x%x" % (entries[k][1], guest - entries[k][0]) if k >= 0 else "0x%x" % guest
    func = func.split("+")[0]
    by_func[func] += n
    code = blob[r["offset"] + start - r["start"]:r["offset"] + end - r["start"]]
    for at, cls in g["classify"](g["disassemble"](code)):
        classes[func][cls] += per_ip.get(start + at, 0)
aot_total = sum(per_unit.values())
print("AOT units: %.1f%% of all samples (guest symbols from libm.so)" % (100.0 * aot_total / total))
for func, n in by_func.most_common(top):
    c = classes[func]
    counted = max(sum(c.values()), 1)
    print("  %5.1f%%  %-28s %s" % (100.0 * n / total, func, ", ".join(
        "%s %.0f%%" % (k, 100.0 * c[k] / counted) for k in g["CLASSES"] if c[k] * 50 >= counted)))
