#!/usr/bin/env python3
"""Read-only estimate of system AOT progress (runs as root on the device host).

Mirrors aot::SourceRanges(): an ARM64 ELF is one job; an APK contributes one job
per stored, page-aligned lib/arm64-v8a/*.so member. Completed jobs are the
published <key>.meta files in the store (all of them were written after the
16:13 deploy, so they match the current build and profile).
"""
import os
import struct
import subprocess
import sys
import zipfile

STORE = "/home/noctis/.local/share/waydroid/data/misc/berberis-aot"
pid = subprocess.run(["lxc-info", "-P", "/var/lib/waydroid/lxc", "-n", "waydroid", "-pH"],
                     capture_output=True, text=True).stdout.strip()
ROOT = f"/proc/{pid}/root"


def arm64(head):
    return (len(head) >= 20 and head[:4] == b"\x7fELF" and head[4] == 2 and head[5] == 1
            and struct.unpack_from("<H", head, 18)[0] == 183)


def ranges(path):
    try:
        f = open(ROOT + path, "rb")
    except OSError:
        return None
    with f:
        head = f.read(64)
        if arm64(head):
            return [(0, os.fstat(f.fileno()).st_size)]
        if head[:2] != b"PK":
            return []
        out = []
        try:
            z = zipfile.ZipFile(f)
        except zipfile.BadZipFile:
            return []
        for info in z.infolist():
            n = info.filename
            if not (n.startswith("lib/arm64-v8a/") and n.endswith(".so")):
                continue
            if info.compress_type != 0 or info.file_size != info.compress_size:
                continue
            f.seek(info.header_offset)
            local = f.read(30)
            nlen, xlen = struct.unpack_from("<HH", local, 26)
            off = info.header_offset + 30 + nlen + xlen
            if off % 4096:
                continue
            f.seek(off)
            if arm64(f.read(64)):
                out.append((off, info.file_size))
        return out


manifest = open(os.path.join(STORE, "packages")).read().splitlines()
assert manifest[0] == "BERBERIS-PACKAGES-1", manifest[0]
paths = sorted({line.split("\t", 1)[1] for line in manifest[1:] if "\t" in line})
jobs, missing, by_kind = [], 0, {}
for p in paths:
    r = ranges(p)
    if r is None:
        missing += 1
        continue
    kind = "apk" if p.endswith(".apk") else "elf"
    for rng in r:
        jobs.append((p, rng))
        by_kind[kind] = by_kind.get(kind, 0) + 1
total_bytes = sum(size for _, (_, size) in jobs)
names = os.listdir(STORE)
done = sum(1 for n in names if len(n) == 69 and n.endswith(".meta"))
done_bytes = sum(os.path.getsize(os.path.join(STORE, n)) for n in names
                 if len(n) == 68 and n.endswith(".aot"))
print(f"manifest lines={len(manifest) - 1} distinct paths={len(paths)} unreadable={missing}")
print(f"jobs (ARM64 sources)={len(jobs)} {by_kind} source bytes={total_bytes / 2**20:.0f} MiB")
print(f"published artifacts={done} artifact bytes={done_bytes / 2**20:.0f} MiB")
print(f"remaining jobs ~= {len(jobs) - done}")
print("largest sources:")
for p, (off, size) in sorted(jobs, key=lambda j: -j[1][1])[:12]:
    print(f"  {size / 2**20:7.1f} MiB  {p}" + (f" @{off}" if off else ""))
print("worker descriptors:")
for w in subprocess.run(["pgrep", "-f", "berberis_aot_worker worker"],
                        capture_output=True, text=True).stdout.split():
    try:
        args = open(f"/proc/{w}/cmdline").read().split("\0")
        for fd in args[2:4]:
            print(f"  {w} fd{fd} -> {os.readlink(f'/proc/{w}/fd/{fd}')}")
        print(f"  {w} args {' '.join(args[4:])}")
    except OSError as e:
        print(f"  {w} {e}")
