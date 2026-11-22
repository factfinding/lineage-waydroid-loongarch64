#!/usr/bin/env python3
"""Second-tier P1.4 analysis (dev box): per guest function profiles of
p14-prof.py or p14-hot.py captures, side by side. Samples in AOT units, JIT
regions (perf map names) and the rest (Berberis runtime by symbol, shared
generated code, kernel) are attributed; guest addresses are mapped to the
symbols of the ARM64 binary. Times are samples / 4999 Hz.

usage: p14-funcs.py [--dump FUNCTION] GUEST_BINARY LABEL=CAPTURE[:STORE]...
GUEST_BINARY is the dev box copy of the ARM64 program; STORE holds the AOT
artifacts of the capture's broker (needed when it ran from AOT). --dump
writes CAPTURE/func-FUNCTION-N.txt: the LoongArch disassembly of the two
units or regions of FUNCTION with the most samples, per instruction
(llvm-objcopy/llvm-objdump 20), when their code was dumped."""
import bisect
import collections
import json
import os
import re
import struct
import subprocess
import sys
import tempfile

RATE = 4999.0
argv = sys.argv[1:]
dump_function = None
if argv[:1] == ["--dump"]:
    dump_function, argv = argv[1], argv[2:]
binary, specs = argv[0], argv[1:]
name = os.path.basename(binary)
syms = []
for line in subprocess.run(["llvm-nm-20", "-n", "--defined-only", binary],
                           capture_output=True, text=True, check=True).stdout.splitlines():
    parts = line.split()
    if len(parts) == 3 and parts[1] in "tTW":
        syms.append((int(parts[0], 16), parts[2]))
addrs = [a for a, _ in syms]


def function(vaddr):
    i = bisect.bisect_right(addrs, vaddr) - 1
    return syms[i][1] if i >= 0 else "?%x" % vaddr


UNIT = struct.Struct("<6Q8I32s")
REGION = re.compile(r"(.*)_(\w+)_la64_0x([0-9a-f]+)\+(\d+)$")


def profile(capture, store):
    info = json.load(open(capture + "/regions.json"))
    base = None
    for line in open(capture + "/maps.txt"):
        fields = line.split()
        if len(fields) >= 6 and fields[5].endswith("/" + name):
            begin = int(fields[0].split("-")[0], 16) - int(fields[2], 16)
            base = begin if base is None else min(base, begin)
    spans = []  # (host start, host end, tier, owner)
    for r in info["regions"]:
        if r["name"].startswith("aot:"):
            artifact, map_offset = r["name"][4:].split("@")
            data = open(os.path.join(store, artifact), "rb").read()
            index_offset, count, chunks_offset = struct.unpack_from("<QQQ", data, 16)
            chunks = [struct.unpack_from("<Q", data, chunks_offset + 32 * i)[0]
                      for i in range(struct.unpack_from("<Q", data, 40)[0])]
            for i in range(count):
                u = UNIT.unpack_from(data, index_offset + i * UNIT.size)
                start = r["start"] + chunks[u[5]] + u[8] - int(map_offset, 16)
                if r["start"] <= start < r["start"] + r["size"]:
                    spans.append((start, start + u[9], "aot", function(u[1]), r,
                                  "aot unit 0x%x+%d" % (u[1], u[7])))
            continue
        m = REGION.match(r["name"])
        if not m:
            continue
        prefix, tier, guest = m.group(1), m.group(2), int(m.group(3), 16)
        if base is not None and guest >= base and (name.endswith(prefix) or
                                                   prefix.endswith("/" + name)):
            owner = function(guest - base)
            label = "%s region 0x%x+%s" % (tier, guest - base, m.group(4))
        else:
            owner = "[" + prefix.split("/")[-1] + "]"
            label = r["name"]
        spans.append((r["start"], r["start"] + r["size"], tier, owner, r, label))
    spans.sort(key=lambda s: s[0])
    starts = [s[0] for s in spans]
    by = collections.Counter()
    per_span, per_ip = collections.Counter(), collections.Counter()
    for line in open(capture + "/samples.txt"):
        parts = line.split(None, 1)
        if not parts:
            continue
        ip = int(parts[0], 16)
        i = bisect.bisect_right(starts, ip) - 1
        if i >= 0 and ip < spans[i][1]:
            by[(spans[i][3], spans[i][2])] += 1
            per_span[i] += 1
            per_ip[ip] += 1
            continue
        rest = parts[1] if len(parts) > 1 else ""
        dso = rest[rest.rfind("(") + 1:rest.rfind(")")] if "(" in rest else "?"
        sym = rest[:rest.rfind("(")].strip() if "(" in rest else rest.strip()
        if "libberberis" in dso:
            by[("runtime:" + sym, "-")] += 1
        elif "memfd:exec" in dso:
            by[("[shared generated code]", "-")] += 1
        elif "kernel" in dso:
            by[("[kernel]", "-")] += 1
        else:
            by[("[" + os.path.basename(dso) + "]", "-")] += 1
    if dump_function:
        mine = sorted((i for i in per_span if spans[i][3] == dump_function),
                      key=lambda i: -per_span[i])
        blob = open(capture + "/code.bin", "rb").read()
        for rank, i in enumerate(mine[:2]):
            start, end, _, _, r, label = spans[i]
            if r.get("offset") is None:
                print("%s: %s has no code dump" % (capture, label))
                continue
            code = blob[r["offset"] + start - r["start"]:r["offset"] + end - r["start"]]
            path = "%s/func-%s-%d.txt" % (capture, dump_function, rank)
            with open(path, "w") as f:
                f.write("%s: %d samples, %d bytes\n" % (label, per_span[i], end - start))
                f.write("\n".join(disassemble(code, start, per_ip)) + "\n")
            print("wrote", path)
    return by, info.get("elapsed")


def disassemble(code, start, per_ip):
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
            lines.append("%5d  %6x  %s" % (per_ip.get(at, 0), at - start, m.group(2)))
    return lines


labels, profiles = [], []
for spec in specs:
    label, _, rest = spec.partition("=")
    capture, _, store = rest.partition(":")
    labels.append(label)
    profiles.append(profile(capture, store))
funcs = collections.defaultdict(lambda: [collections.Counter() for _ in labels])
for j, (by, _) in enumerate(profiles):
    for (owner, tier), n in by.items():
        funcs[owner][j][tier] += n
totals = [sum(by.values()) for by, _ in profiles]
print("%-34s" % "function" + "".join("%18s" % l for l in labels) + "   ratio(last/first)")
print("%-34s" % "total ms" + "".join("%18.0f" % (t / RATE * 1000) for t in totals) +
      "   %.3f" % (totals[-1] / max(totals[0], 1)))
print("%-34s" % "elapsed s" + "".join("%18s" % ("%.2f" % e if e else "-") for _, e in profiles))
rows = sorted(funcs.items(), key=lambda kv: -max(sum(c.values()) for c in kv[1]))
for owner, counters in rows:
    ns = [sum(c.values()) for c in counters]
    if max(ns) < 0.002 * max(totals):
        continue
    cells = []
    for c in counters:
        n = sum(c.values())
        tiers = "/".join("%s%d" % (t[0], 100 * k // n) for t, k in c.most_common(2)) if n else ""
        cells.append("%8.1f %-9s" % (n / RATE * 1000, tiers))
    ratio = "%.3f" % (ns[-1] / ns[0]) if ns[0] else "-"
    print("%-34s" % owner[:34] + "".join(cells) + "   " + ratio)
