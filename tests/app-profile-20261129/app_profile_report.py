#!/usr/bin/env python3
"""Report of app-profile-start/stop.sh output: where the sampled CPU time of
an app went (by code category, thread and 5 s slice), what the threads were
doing (running, sleeping, waiting for disk) and how much the process read.
Usage: app_profile_report.py PREFIX   (PREFIX.script, PREFIX.threads.jsonl)"""
import collections
import json
import re
import sys

prefix = sys.argv[1]
HZ = 499
LINE = re.compile(r"^\s*(.+?)\s+(\d+)\s+([\d.]+):\s+([0-9a-f]+)\s+(.*?)\s+\((.*)\)\s*$")


def category(ip, sym, dso):
    d = re.sub(r"\+0x[0-9a-f]+$", "", dso)
    if d.endswith(".aot"):
        return "AOT 代码", d.rsplit("/", 1)[-1][:12]
    if "memfd:exec" in d:
        return "JIT 代码", "memfd"
    if d == "[unknown]":
        return ("内核", sym) if int(ip, 16) >= 0x9000000000000000 else ("未知用户地址", sym)
    base = d.rsplit("/", 1)[-1]
    if base.startswith("libberberis"):
        return ("Berberis 运行时" if base == "libberberis_arm64.so" else "Berberis 代理库"), sym
    if base in ("libgallium_dri.so", "libGLESv2_mesa.so", "libEGL_mesa.so", "libdrm_amdgpu.so",
                "libdrm.so", "libglapi.so") or "/egl/" in d or "vulkan" in base:
        return "图形驱动", base
    if base.startswith(("libart", "libdexfile", "libopenjdk", "libjavacore", "libnativeloader")):
        return "ART（Java）", base
    if base in ("libc.so", "libm.so", "libdl.so", "linker64"):
        return "libc/libm", base
    return "其他原生库", base


samples = []
for line in open(prefix + ".script", errors="replace"):
    m = LINE.match(line)
    if not m:
        continue
    comm, tid, t, ip, sym, dso = m.groups()
    cat, detail = category(ip, sym, dso)
    samples.append((float(t), comm.strip(), tid, cat, detail, sym, dso))
if not samples:
    sys.exit("no samples")
t0, t1 = samples[0][0], samples[-1][0]
span = t1 - t0
total = len(samples)
print("采样 %d 个，%.1f 秒，平均 %.2f 个 CPU 忙" % (total, span, total / HZ / span))

cats = collections.Counter(s[3] for s in samples)
print("\n== 按代码类别")
for c, n in cats.most_common():
    print("  %-16s %6.1f%%  %6.1f CPU 秒" % (c, 100 * n / total, n / HZ))

aot = collections.Counter(s[4] for s in samples if s[3] == "AOT 代码")
print("\n== AOT 产物（前 8，按样本）")
for k, n in aot.most_common(8):
    print("  %-14s %6.1f%%" % (k, 100 * n / total))

for c in ("Berberis 运行时", "ART（Java）", "图形驱动", "libc/libm", "其他原生库", "内核"):
    sub = collections.Counter(s[5] if c != "其他原生库" else s[4] for s in samples if s[3] == c)
    if not sub:
        continue
    print("\n== %s：前 8" % c)
    for k, n in sub.most_common(8):
        print("  %6.2f%%  %s" % (100 * n / total, k[:90]))

threads = collections.Counter((s[1], s[2]) for s in samples)
print("\n== 线程（前 12，CPU 秒和类别）")
for (comm, tid), n in threads.most_common(12):
    sub = collections.Counter(s[3] for s in samples if s[2] == tid)
    parts = ", ".join("%s %d%%" % (c, round(100 * k / n)) for c, k in sub.most_common(4))
    print("  %-18s %6s %6.1f CPU 秒  %s" % (comm, tid, n / HZ, parts))

print("\n== 每 5 秒（CPU 数，主要类别）")
slices = collections.defaultdict(collections.Counter)
for s in samples:
    slices[int((s[0] - t0) // 5)][s[3]] += 1
for i in sorted(slices):
    c = slices[i]
    n = sum(c.values())
    parts = ", ".join("%s %.1f" % (k, v / HZ / 5) for k, v in c.most_common(4))
    print("  %3d–%3d s  %4.1f CPU  %s" % (i * 5, i * 5 + 5, n / HZ / 5, parts))

rows = [json.loads(l) for l in open(prefix + ".threads.jsonl")]
print("\n== 线程状态（每 200 ms 一次，%d 次；R 运行/就绪，S 睡眠，D 等磁盘）" % len(rows))
state = collections.defaultdict(collections.Counter)
names = {}
for r in rows:
    for tid, comm, st, ticks in r["threads"]:
        state[tid][st] += 1
        names[tid] = comm
top = [tid for (comm, tid), n in threads.most_common(12)]
for tid in top:
    c = state.get(tid)
    if not c:
        continue
    n = sum(c.values())
    print("  %-18s %6s  R %3d%%  S %3d%%  D %3d%%" % (names.get(tid, "?"), tid, 100 * c["R"] / n,
                                                   100 * c["S"] / n, 100 * c["D"] / n))
d_threads = collections.Counter()
for r in rows:
    for tid, comm, st, ticks in r["threads"]:
        if st == "D":
            d_threads[comm] += 1
if d_threads:
    print("  等磁盘（D）最多的线程：" + ", ".join("%s %.1f 秒" % (k, v * 0.2) for k, v in d_threads.most_common(6)))

print("\n== 读写（/proc/PID/io，每 5 秒）")
first = rows[0]
for i in range(0, len(rows) - 1, 25):
    a, b = rows[i], rows[min(i + 25, len(rows) - 1)]
    dt = b["t"] - a["t"]
    if dt <= 0:
        continue
    rd = (b["io"].get("read_bytes", 0) - a["io"].get("read_bytes", 0)) / dt / 1e6
    rc = (b["io"].get("rchar", 0) - a["io"].get("rchar", 0)) / dt / 1e6
    print("  %5.0f s  读盘 %6.1f MB/s  读调用 %6.1f MB/s" % (a["t"] - first["t"], rd, rc))
