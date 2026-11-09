#!/usr/bin/env python3
"""Compare two isolated bridges on previously built open-source ARM workloads.

Read DEVICE.md first. Keeps the installed bridge and device properties intact.
Uses the same ELF for both bridges and native LA64 output as the checksum oracle.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shlex
import statistics
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('native_bench', ROOT / 'scripts/run-native-translation-bench.py')
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)
p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--build', type=Path, required=True)
p.add_argument('--baseline', type=Path, required=True)
p.add_argument('--candidate', type=Path, required=True)
p.add_argument('--output', type=Path, required=True)
p.add_argument('--cases', nargs='+', choices=bench.CASES, default=['montecarlo', 'lu', 'fft', 'IndirectAddressing-dbl', 'lzma'])
p.add_argument('--rounds', type=int, default=5)
a = p.parse_args()
if a.rounds < 1:
    p.error('rounds must be positive')
a.output.mkdir(parents=True, exist_ok=False)

def remote(cmd, **kw):
    return subprocess.run(['ssh', 'la64-root', shlex.join(map(str, cmd))], timeout=300, check=True, **kw)

def read(cmd):
    return remote(cmd, capture_output=True, text=True).stdout.strip()

lxc = bench.LXC
if read(['lxc-info', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '-sH']) != 'RUNNING':
    raise RuntimeError('Waydroid must be running')
boot = read(['cat', '/proc/sys/kernel/random/boot_id'])
installed = read([*lxc, '/system/bin/sha256sum', '/system/lib64/libberberis_arm64.so'])
props = read([*lxc, '/system/bin/getprop'])
(a.output / 'properties-before.txt').write_text(props + '\n')
build = json.loads((a.build / 'build.json').read_text())
directory = '/data/local/tmp/simd-ir-workloads-' + str(time.time_ns())
read([*lxc, '/system/bin/mkdir', '-p', directory])
files = {}
for arch in ['loongarch64', 'aarch64']:
    for name in {bench.CASES[case][0] for case in a.cases}:
        path = a.build / arch / 'bin' / name
        if hashlib.sha256(path.read_bytes()).hexdigest() != build['binaries'][arch + '/' + name]:
            raise RuntimeError('build artifact changed: ' + str(path))
        files[arch + '/' + name] = path
files.update({'baseline/libberberis_arm64.so': a.baseline, 'candidate/libberberis_arm64.so': a.candidate})
sha = {}
for name, source in files.items():
    target = directory + '/' + name
    shell = 'mkdir -p ' + shlex.quote(str(Path(target).parent)) + ' && cat > ' + shlex.quote(target) + ' && chmod 0700 ' + shlex.quote(target)
    with source.open('rb') as stream:
        remote([*lxc, '/system/bin/sh', '-c', shell], stdin=stream)
    sha[name] = hashlib.sha256(source.read_bytes()).hexdigest()
    if read([*lxc, '/system/bin/sha256sum', target]).split()[0] != sha[name]:
        raise RuntimeError('staged hash mismatch: ' + name)
for variant in ['baseline', 'candidate']:
    listing = read([*lxc, '/system/bin/env', 'LD_LIBRARY_PATH=' + directory + '/' + variant,
                    '/system/bin/linker64', '--list', '/system/bin/berberis_program_runner_arm64'])
    (a.output / (variant + '-libraries.txt')).write_text(listing + '\n')
    if directory + '/' + variant + '/libberberis_arm64.so' not in listing:
        raise RuntimeError('isolated bridge was not selected')
metadata = dict(build=build, sha256=sha, remote=directory, boot=boot, installed=installed,
                rounds=a.rounds, cases=a.cases, cpu=0, env=bench.ENV)
(a.output / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
references, rows = {}, []

def execute(case, variant, round_index):
    binary, *params = bench.CASES[case]
    read([*lxc, '/system/bin/input', 'keyevent', 'KEYCODE_WAKEUP'])
    cmd = [*lxc, '/system/bin/timeout', '240', '/system/bin/taskset', '1', '/system/bin/env', *bench.ENV]
    arch = 'loongarch64' if variant == 'native' else 'aarch64'
    if variant != 'native':
        cmd += ['LD_LIBRARY_PATH=' + directory + '/' + variant, '/system/bin/berberis_program_runner_arm64']
    cmd += [directory + '/' + arch + '/' + binary, *params]
    stem = f'{case}-{variant}-{round_index}'
    (a.output / (stem + '.command.json')).write_text(json.dumps(cmd) + '\n')
    with (a.output / (stem + '.stdout')).open('w') as out, (a.output / (stem + '.stderr')).open('w') as err:
        remote(cmd, stdout=out, stderr=err)
    result = bench.parse((a.output / (stem + '.stdout')).read_text())
    if variant == 'native':
        references[case] = result[0]['output']
    for row in result:
        bench.compare(references[case], row['output'], case)
        row.update(case=case, variant=variant, round=round_index)
    rows.extend(result)
    (a.output / 'rows.json').write_text(json.dumps(rows, indent=2) + '\n')

for case in a.cases:
    execute(case, 'native', -1)
for rnd in range(a.rounds):
    for case in a.cases:
        for variant in (['baseline', 'candidate'] if rnd % 2 == 0 else ['candidate', 'baseline']):
            execute(case, variant, rnd)
        print(f'round {rnd + 1}: {case} correct', flush=True)
summary = {}
for case in a.cases:
    item = {}
    for variant in ['baseline', 'candidate']:
        data = [r for r in rows if r['case'] == case and r['variant'] == variant]
        warm = [r['seconds'] for r in data if r['iteration'] > 0]
        item[variant] = dict(warm=statistics.median(warm), min=min(warm), max=max(warm),
                             first=statistics.median(r['seconds'] for r in data if r['iteration'] == 0))
    item['change_percent'] = 100 * (item['candidate']['warm'] / item['baseline']['warm'] - 1)
    summary[case] = item
(a.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
final_props = read([*lxc, '/system/bin/getprop'])
(a.output / 'properties-after.txt').write_text(final_props + '\n')
if boot != read(['cat', '/proc/sys/kernel/random/boot_id']) or installed != read([*lxc, '/system/bin/sha256sum', '/system/lib64/libberberis_arm64.so']):
    raise RuntimeError('host or installed bridge changed')
if [r for r in props.splitlines() if r.startswith('[berberis.')] != [r for r in final_props.splitlines() if r.startswith('[berberis.')]:
    raise RuntimeError('Berberis properties changed')
print(json.dumps(summary, indent=2), flush=True)
