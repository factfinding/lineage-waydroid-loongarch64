#!/usr/bin/env python3
"""Classifies `perf script -F comm,tid,ip,sym,dso,dsoff` samples of one
translated app by execution tier, using the app's Berberis perf map and the
unstripped libberberis for runtime symbols. Usage:
  p0_tiers.py SCRIPT PERF_MAP LIBBERBERIS_SYMBOLS [TOP_THREADS]"""
import bisect
import collections
import re
import subprocess
import sys

script, perf_map, symbols = sys.argv[1:4]
top_threads = int(sys.argv[4]) if len(sys.argv) > 4 else 8

regions = []
for line in open(perf_map, errors="replace"):
    p = line.split()
    if len(p) >= 3:
        try:
            regions.append((int(p[0], 16), int(p[1], 16), p[2]))
        except ValueError:
            pass
regions.sort()
starts = [r[0] for r in regions]


def region_kind(name):
    for kind in ("hot_la64", "cached_la64", "lite_la64"):
        if kind in name:
            return {"hot_la64": "jit gear-up", "cached_la64": "jit from cache",
                    "lite_la64": "jit first gear"}[kind]
    return "jit other (" + name.split("_0x")[0][-24:] + ")"


loads, syms = [], []
for line in subprocess.run(["readelf", "-lW", symbols], capture_output=True, text=True).stdout.splitlines():
    p = line.split()
    if p and p[0] == "LOAD":
        loads.append((int(p[1], 16), int(p[2], 16), int(p[4], 16)))
for line in subprocess.run(["nm", "-n", "-S", "-C", "--defined-only", symbols], capture_output=True,
                           text=True).stdout.splitlines():
    p = line.split(None, 3)
    if len(p) == 4 and p[2] in "tTwW":
        syms.append((int(p[0], 16), int(p[1], 16), p[3]))
sym_starts = [s[0] for s in syms]


def symbol(off):
    for o, v, sz in loads:
        if o <= off < o + sz:
            va = off - o + v
            i = bisect.bisect_right(sym_starts, va) - 1
            return syms[i][2] if i >= 0 and va < syms[i][0] + max(syms[i][1], 1) else "?"
    return "?"


def runtime_kind(name):
    if any(x in name for x in ("Interpret", "SemanticsPlayer", "Decoder<", "interpreter")):
        return "runtime: interpreter"
    if any(x in name for x in ("opt::", "LiteTranslat", "UnifiedNative", "Assembler", "MachineCode",
                               "TryLite", "TranslateRegion", "PreciseFpLane", "Emitter", "Lowering")):
        return "runtime: compiler"
    if any(x in name for x in ("PersistentCode", "Persistent", "Aot", "aot::", "SHA256", "FileKey")):
        return "runtime: cache/AOT"
    if any(x in name for x in ("Dispatch", "RunGeneratedCode", "HandleNoExec", "HandleInterpret",
                               "TranslationCache", "HandleLite")):
        return "runtime: dispatch"
    if any(x in name for x in ("HostCall", "Wrapped", "Trampoline", "RunGuest", "GuestCall",
                               "setjmp", "longjmp")):
        return "runtime: host calls"
    if any(x in name for x in ("Signal", "signal")):
        return "runtime: signals"
    return "runtime: other"


LINE = re.compile(r"^\s*(.+?)\s+(\d+)\s+([0-9a-f]+)\s+(.*?)\s+\((.*)\)\s*$")
total = collections.Counter()
by_thread = collections.defaultdict(collections.Counter)
runtime_syms = collections.Counter()
native_libs = collections.Counter()
cache = {}
n = 0
for line in open(script, errors="replace"):
    m = LINE.match(line)
    if not m:
        continue
    comm, tid, ip, sym, dso = m.groups()
    ip = int(ip, 16)
    n += 1
    if ip >= 0x9000000000000000:
        kind = "kernel"
    else:
        i = bisect.bisect_right(starts, ip) - 1
        if i >= 0 and ip < regions[i][0] + regions[i][1]:
            kind = region_kind(regions[i][2])
        elif "memfd:exec" in dso:
            kind = "generated, not in perf map (shared FP leaves, wrappers)"
        elif "libberberis_arm64.so" in dso:
            off = int(dso.rsplit("+0x", 1)[1], 16) if "+0x" in dso else 0
            name = cache.get(off)
            if name is None:
                name = cache[off] = symbol(off)
            kind = runtime_kind(name)
            runtime_syms[name] += 1
        elif "berberis-aot" in dso or "berberis_aot" in dso:
            kind = "aot"
        else:
            lib = dso.split("+0x")[0].rsplit("/", 1)[-1]
            kind = "native host library"
            native_libs[lib] += 1
    total[kind] += 1
    by_thread[comm][kind] += 1

print(f"{n} samples")
for kind, c in total.most_common():
    print(f"  {c / n:6.1%}  {kind}")
print("\nnative host libraries:")
for lib, c in native_libs.most_common(10):
    print(f"  {c / n:6.1%}  {lib}")
print("\nlibberberis symbols:")
for name, c in runtime_syms.most_common(15):
    print(f"  {c / n:6.1%}  {name[:110]}")
print("\nbusiest threads:")
for comm, counter in sorted(by_thread.items(), key=lambda kv: -sum(kv[1].values()))[:top_threads]:
    t = sum(counter.values())
    parts = ", ".join(f"{k} {c / t:.0%}" for k, c in counter.most_common(5))
    print(f"  {t / n:6.1%}  {comm}: {parts}")
