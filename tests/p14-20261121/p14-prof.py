#!/usr/bin/env python3
"""Second-tier P1.4 analysis (root on the device host): sample a whole run of
one benchmark case with a variant's environment, for per-function profiles of
programs whose phases run one after another (TSVC). Unlike p14-hot.py the
sampling covers the process from start to exit; the generated code is dumped
once at DUMP seconds, and the Berberis perf map is read after exit, so JIT
regions created after the dump are still named. Read-only apart from OUTDIR.

usage: p14-prof.py OUTDIR ENVFILE CPUMASK DUMP BINARY [ARGS...]"""
import json
import os
import signal
import subprocess
import sys
import time

out, envfile, mask, dump_at, binary, *args = sys.argv[1:]
DATA = "/home/noctis/.local/share/waydroid/data/local/tmp"
LXC = ["lxc-attach", "-P", "/var/lib/waydroid/lxc", "-n", "waydroid", "--"]
os.makedirs(out, exist_ok=True)
env = [line.strip() for line in open(envfile) if line.strip()]
start = time.time()
proc = subprocess.Popen(LXC + ["/system/bin/taskset", mask, "/system/bin/env"] + env +
                        ["/system/bin/berberis_program_runner_arm64", binary] + args,
                        stdout=open(out + "/stdout.txt", "w"), stderr=open(out + "/stderr.txt", "w"))
pid = None
for _ in range(500):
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
    time.sleep(0.005)
if not pid:
    sys.exit("process not found")
perf = subprocess.Popen(["perf", "record", "-q", "-F", "4999", "-e", "cycles", "-p", str(pid),
                         "-o", f"{out}/perf.data"])
nspid = [l.split()[-1] for l in open(f"/proc/{pid}/status") if l.startswith("NSpid")][0]
regions, maps, dumped = [], "", False


def dump():
    with open(f"/proc/{pid}/mem", "rb") as mem, open(f"{out}/code.bin", "wb") as blob:
        def one(begin, size, name):
            try:
                mem.seek(begin)
                data = mem.read(size)
            except OSError:
                return
            regions.append({"start": begin, "size": len(data), "name": name, "offset": blob.tell()})
            blob.write(data)
        try:
            with open(f"{DATA}/perf-{nspid}.map") as m:
                for line in m:
                    fields = line.split(maxsplit=2)
                    if len(fields) == 3 and line.endswith("\n"):  # Not a line being written.
                        one(int(fields[0], 16), int(fields[1], 16), fields[2].strip())
        except OSError:
            pass
        for line in open(f"/proc/{pid}/maps"):
            fields = line.split()
            if len(fields) >= 6 and fields[5].endswith(".aot") and "x" in fields[1]:
                begin, end = (int(x, 16) for x in fields[0].split("-"))
                one(begin, end - begin, "aot:" + os.path.basename(fields[5]) + "@" + fields[2])


while proc.poll() is None:
    try:
        maps = open(f"/proc/{pid}/maps").read() or maps  # Empty while exiting.
        if not dumped and time.time() - start >= float(dump_at):
            dump()
            dumped = True
    except OSError:
        pass
    time.sleep(0.1)
elapsed = time.time() - start
time.sleep(0.2)
if perf.poll() is None:
    perf.send_signal(signal.SIGINT)
perf.wait()
# Regions created after the dump: named, without code.
known = {r["start"] for r in regions}
try:
    with open(f"{DATA}/perf-{nspid}.map") as m:
        for line in m:
            fields = line.split(maxsplit=2)
            if len(fields) == 3 and int(fields[0], 16) not in known:
                regions.append({"start": int(fields[0], 16), "size": int(fields[1], 16),
                                "name": fields[2].strip(), "offset": None})
except OSError:
    pass
open(f"{out}/maps.txt", "w").write(maps)
json.dump({"pid": pid, "nspid": nspid, "regions": regions, "elapsed": elapsed},
          open(f"{out}/regions.json", "w"))
with open(f"{out}/samples.txt", "w") as f:
    subprocess.run(["perf", "script", "-i", f"{out}/perf.data", "-F", "ip,sym,dso"],
                   stdout=f, stderr=subprocess.DEVNULL)
print(f"pid {pid} nspid {nspid} regions {len(regions)} dumped {dumped} "
      f"elapsed {elapsed:.2f} exit {proc.returncode}")
