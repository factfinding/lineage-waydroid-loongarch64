#!/usr/bin/env python3
"""On the device host as root, read-only: the version 2 AOT artifacts the
running Genshin process maps, including replaced ones ("(deleted)", read via
/proc/PID/map_files), each identified by comparing its units' stored source
bytes with the Genshin libraries at the units' file offsets; with its CPU
share from the last perf sample (/root/genshin-aot-dso.txt)."""
import glob
import os
import re
import struct
import subprocess

S = "/home/noctis/.local/share/waydroid/data/misc/berberis-aot"
APP = "/home/noctis/.local/share/waydroid/data/app"

share = {}
for line in open("/root/genshin-aot-dso.txt"):
    m = re.match(r"\s*([\d.]+)%\s+(\S+)\.aot", line)
    if m:
        share[m.group(2)] = share.get(m.group(2), 0.0) + float(m.group(1))

pid = subprocess.run(["pgrep", "-f", "^com.miHoYo.ys.bilibili$"], capture_output=True,
                     text=True).stdout.split()[0]
artifacts = {}  # key -> (readable path, deleted)
for line in open("/proc/%s/maps" % pid):
    m = re.search(r"/([0-9a-f]{64})\.aot( \(deleted\))?$", line.rstrip())
    if not m or m.group(1) in artifacts:
        continue
    path = "%s/%s.aot" % (S, m.group(1))
    if m.group(2) or not os.path.exists(path):
        path = "/proc/%s/map_files/%s" % (pid, line.split()[0])
    artifacts[m.group(1)] = (path, bool(m.group(2)))

libs = {os.path.basename(p): open(p, "rb").read()
        for p in glob.glob(APP + "/*/com.miHoYo.ys.bilibili-*/lib/arm64/*.so")}


def identify(blob, units, index):
    votes = {}
    for i in range(0, units, max(1, units // 16)):
        file_offset, vaddr, source_offset = struct.unpack_from("<3Q", blob, index + i * 112)
        size, = struct.unpack_from("<I", blob, index + i * 112 + 48)
        for base in (0, index):
            source = blob[base + source_offset:base + source_offset + size]
            if len(source) != size or not size:
                continue
            for name, data in libs.items():
                if data[file_offset:file_offset + size] == source:
                    votes[name] = votes.get(name, 0) + 1
    return sorted(votes.items(), key=lambda kv: -kv[1])[:2]


rows = []
for key, (path, deleted) in artifacts.items():
    with open(path, "rb") as f:
        blob = f.read()
    magic, _, index, units = struct.unpack_from("<4Q", blob)
    rows.append((share.get(key, 0.0), key[:8], deleted, units, len(blob) >> 20,
                 identify(blob, units, index)))
print("AOT share of the samples: %.1f%%" % sum(share.values()))
for r in sorted(rows, reverse=True):
    print("%5.1f%%  %s%s  units %7d  %4d MB  %s" % (r[0], r[1], " (deleted)" if r[2] else "",
          r[3], r[4], r[5]))
