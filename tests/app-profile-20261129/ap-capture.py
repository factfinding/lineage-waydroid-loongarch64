#!/usr/bin/env python3
"""On the device host as root, while the app still runs (app-profile-stop.sh
calls it after perf script): keeps what is needed to read the host code the
samples ran.
  - /root/ap-TAG.perf-NSPID.map: the Berberis perf maps (berberis.profiling)
    of the app's processes;
  - /root/ap-TAG.jit.bin + .jit.json: the code of every JIT region that has a
    sample in the main process, read from /proc/PID/mem (the latest perf map
    record covering the sample; regions overlapped by later records are
    counted);
  - /root/ap-TAG-aot/KEY.aot: every AOT artifact mapped by the main process
    that has samples, copied through /proc/PID/map_files (the mapped inode,
    even if the store replaced the file since);
  - /root/ap-TAG.logcat: the Berberis lines of the log (aot_diagnostics).
Usage: ap-capture.py TAG"""
import bisect
import collections
import json
import os
import re
import shutil
import subprocess
import sys

tag = sys.argv[1]
root = "/root/ap-" + tag
pkg, main, pids = open(root + ".pids").read().split()
pids = pids.split(",")
DATA = "/home/noctis/.local/share/waydroid/data"


def nspid(pid):
    for line in open("/proc/%s/status" % pid):
        if line.startswith("NSpid"):
            return line.split()[-1]
    return None


# Perf maps.
maps = {}
for pid in pids:
    try:
        ns = nspid(pid)
    except OSError:
        continue
    for d in ("%s/data/%s" % (DATA, pkg), "%s/local/tmp" % DATA):
        p = "%s/perf-%s.map" % (d, ns)
        if os.path.exists(p):
            shutil.copyfile(p, "%s.perf-%s.map" % (root, ns))
            maps[pid] = "%s.perf-%s.map" % (root, ns)
            break
print("perf maps:", {k: os.path.getsize(v) for k, v in maps.items()})

# Samples (ip of JIT code, dso of AOT code).
LINE = re.compile(r"^\s*(.+?)\s+(\d+)\s+([\d.]+):\s+([0-9a-f]+)\s+(.*?)\s+\((.*)\)\s*$")
jit_ips = collections.Counter()
aot = collections.Counter()
for line in open(root + ".script", errors="replace"):
    m = LINE.match(line)
    if not m:
        continue
    dso = m.group(6)
    if "memfd:exec" in dso:
        jit_ips[int(m.group(4), 16)] += 1
    elif ".aot" in dso:
        aot[re.sub(r"\+0x[0-9a-f]+$", "", dso).rsplit("/", 1)[-1]] += 1

# JIT regions of the main process.
records = []
if main in maps:
    for i, line in enumerate(open(maps[main], errors="replace")):
        parts = line.split(maxsplit=2)
        if len(parts) == 3:
            records.append((int(parts[0], 16), int(parts[1], 16), parts[2].strip(), i))
records.sort()
starts = [r[0] for r in records]
chosen = {}
unmatched = 0
overlapped = 0
for ip, n in jit_ips.items():
    # The latest record (largest line number) that covers ip.
    best = None
    j = bisect.bisect_right(starts, ip) - 1
    while j >= 0 and ip - records[j][0] < (1 << 24):
        s, size, name, line_no = records[j]
        if s <= ip < s + size and (best is None or line_no > best[3]):
            if best is not None:
                overlapped += n
            best = records[j]
        j -= 1
    if best is None:
        unmatched += n
        continue
    chosen.setdefault(best, 0)
    chosen[best] += n
regions = []
with open("/proc/%s/mem" % main, "rb") as mem, open(root + ".jit.bin", "wb") as blob:
    for (s, size, name, line_no), n in sorted(chosen.items()):
        try:
            mem.seek(s)
            data = mem.read(size)
        except OSError:
            continue
        regions.append({"start": s, "size": size, "name": name, "line": line_no,
                        "samples": n, "offset": blob.tell()})
        blob.write(data)
json.dump({"pid": main, "nspid": nspid(main), "records": len(records), "regions": regions,
           "jit_samples": sum(jit_ips.values()), "unmatched": unmatched,
           "overlapped": overlapped}, open(root + ".jit.json", "w"))
print("jit: %d samples, %d regions dumped (%d bytes), unmatched %d, overlapped %d, records %d" % (
    sum(jit_ips.values()), len(regions), os.path.getsize(root + ".jit.bin"), unmatched,
    overlapped, len(records)))

# AOT artifacts with samples, through the main process's mappings.
os.makedirs(root + "-aot", exist_ok=True)
seen = set()
for line in open("/proc/%s/maps" % main):
    parts = line.split()
    if len(parts) < 6 or not parts[5].endswith(".aot"):
        continue
    name = parts[5].rsplit("/", 1)[-1]
    if name in seen or aot[name] < 20:
        continue
    seen.add(name)
    src = "/proc/%s/map_files/%s" % (main, parts[0])
    try:
        shutil.copyfile(src, "%s-aot/%s" % (root, name))
    except OSError as e:
        print("aot copy failed", name, e)
print("aot: copied %d artifacts: %s" % (len(seen), ", ".join(
    "%s %d" % (n[:12], aot[n]) for n in sorted(seen, key=lambda x: -aot[x]))))

# Berberis log lines (aot_diagnostics summaries, translation errors).
out = subprocess.run(["lxc-attach", "-P", "/var/lib/waydroid/lxc", "-n", "waydroid", "--clear-env",
                      "--", "/system/bin/logcat", "-d"], capture_output=True, text=True,
                     errors="replace").stdout
with open(root + ".logcat", "w") as f:
    f.writelines(l + "\n" for l in out.splitlines() if "berberis" in l.lower())
print("logcat: %d berberis lines" % sum(1 for _ in open(root + ".logcat")))
