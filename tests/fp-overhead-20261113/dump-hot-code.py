#!/usr/bin/env python3
# Runs ON the LA64 host as root. Attach to a running translated benchmark,
# sample it with perf, and dump every generated region listed in its Berberis
# perf map from /proc/PID/mem so host PCs can be disassembled offline.
# Usage: dump-hot-code.py PATTERN OUTDIR [SECONDS]
import json
import os
import subprocess
import sys
import time

pattern, out = sys.argv[1], sys.argv[2]
seconds = float(sys.argv[3]) if len(sys.argv) > 3 else 3.0
DATA = '/home/noctis/.local/share/waydroid/data/local/tmp'
os.makedirs(out, exist_ok=True)

pid = None
for _ in range(200):
    for entry in os.listdir('/proc'):
        if not entry.isdigit():
            continue
        try:
            cmd = open(f'/proc/{entry}/cmdline', 'rb').read().replace(b'\0', b' ').decode()
        except OSError:
            continue
        if cmd.split() and cmd.split()[0].endswith('berberis_program_runner_arm64') and pattern in cmd:
            pid = int(entry)
    if pid:
        break
    time.sleep(0.05)
if not pid:
    sys.exit('process not found')
nspid = [l.split()[-1] for l in open(f'/proc/{pid}/status') if l.startswith('NSpid')][0]
time.sleep(1.0)  # let hot regions reach their optimized tier
subprocess.run(['perf', 'record', '-q', '-F', '9999', '-e', 'cycles', '-p', str(pid),
                '-o', f'{out}/perf.data', '--', 'sleep', str(seconds)], check=True)
regions = []
with open(f'{DATA}/perf-{nspid}.map') as m, open(f'/proc/{pid}/mem', 'rb') as mem, \
        open(f'{out}/code.bin', 'wb') as blob:
    for line in m:
        start, size, name = line.split(maxsplit=2)
        start, size = int(start, 16), int(size, 16)
        try:
            mem.seek(start)
            data = mem.read(size)
        except OSError:
            continue
        regions.append({'start': start, 'size': size, 'name': name.strip(), 'offset': blob.tell()})
        blob.write(data)
json.dump({'pid': pid, 'nspid': nspid, 'regions': regions}, open(f'{out}/regions.json', 'w'))
subprocess.run(f'cp {DATA}/berberis-costs-{nspid}.map {out}/costs.map', shell=True)
with open(f'{out}/samples.txt', 'w') as f:
    subprocess.run(['perf', 'script', '-i', f'{out}/perf.data', '-F', 'ip,sym,dso'],
                   stdout=f, stderr=subprocess.DEVNULL)
print(f'pid {pid} nspid {nspid} regions {len(regions)}')
