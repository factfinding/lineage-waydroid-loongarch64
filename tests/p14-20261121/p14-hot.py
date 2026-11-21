#!/usr/bin/env python3
"""Second-tier P1.4 analysis (root on the device host): run one benchmark case
with a variant's environment on cpu0, sample it with perf, and dump the
generated code it runs: JIT regions from the Berberis perf map
(BERBERIS_PROFILING=1) and AOT code from the artifact mappings, so that host
PCs can be disassembled offline. Read-only apart from OUTDIR.

usage: p14-hot.py OUTDIR ENVFILE DELAY SECONDS BINARY [ARGS...]"""
import json
import os
import subprocess
import sys
import time

out, envfile, delay, seconds, binary, *args = sys.argv[1:]
DATA = "/home/noctis/.local/share/waydroid/data/local/tmp"
LXC = ["lxc-attach", "-P", "/var/lib/waydroid/lxc", "-n", "waydroid", "--"]
os.makedirs(out, exist_ok=True)
env = [line.strip() for line in open(envfile) if line.strip()]
proc = subprocess.Popen(LXC + ["/system/bin/taskset", "1", "/system/bin/env"] + env +
                        ["/system/bin/berberis_program_runner_arm64", binary] + args,
                        stdout=open(out + "/stdout.txt", "w"), stderr=open(out + "/stderr.txt", "w"))
pid = None
for _ in range(200):
    for entry in os.listdir("/proc"):
        if not entry.isdigit():
            continue
        try:
            cmd = open(f"/proc/{entry}/cmdline", "rb").read().split(b"\0")
        except OSError:
            continue
        if cmd and cmd[0].endswith(b"berberis_program_runner_arm64") and binary.encode() in cmd:
            pid = int(entry)
    if pid:
        break
    time.sleep(0.02)
if not pid:
    sys.exit("process not found")
nspid = [l.split()[-1] for l in open(f"/proc/{pid}/status") if l.startswith("NSpid")][0]
time.sleep(float(delay))
subprocess.run(["perf", "record", "-q", "-F", "9999", "-e", "cycles", "-p", str(pid),
                "-o", f"{out}/perf.data", "--", "sleep", seconds], check=True)
regions = []
with open(f"/proc/{pid}/mem", "rb") as mem, open(f"{out}/code.bin", "wb") as blob:
    def dump(start, size, name):
        try:
            mem.seek(start)
            data = mem.read(size)
        except OSError:
            return
        regions.append({"start": start, "size": len(data), "name": name, "offset": blob.tell()})
        blob.write(data)
    try:
        with open(f"{DATA}/perf-{nspid}.map") as m:
            for line in m:
                start, size, name = line.split(maxsplit=2)
                dump(int(start, 16), int(size, 16), name.strip())
    except OSError:
        pass
    for line in open(f"/proc/{pid}/maps"):
        fields = line.split()
        if len(fields) >= 6 and fields[5].endswith(".aot") and "x" in fields[1]:
            start, end = (int(x, 16) for x in fields[0].split("-"))
            dump(start, end - start, "aot:" + os.path.basename(fields[5]) + "@" + fields[2])
maps = open(f"/proc/{pid}/maps").read()
proc.wait()
open(f"{out}/maps.txt", "w").write(maps)
json.dump({"pid": pid, "nspid": nspid, "regions": regions}, open(f"{out}/regions.json", "w"))
with open(f"{out}/samples.txt", "w") as f:
    subprocess.run(["perf", "script", "-i", f"{out}/perf.data", "-F", "ip,sym,dso"],
                   stdout=f, stderr=subprocess.DEVNULL)
print(f"pid {pid} nspid {nspid} regions {len(regions)} exit {proc.returncode}")
