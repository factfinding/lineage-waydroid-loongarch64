#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Compare Android-native LA64 with ARM64 through the installed Berberis.

Read DEVICE.md first. Stages only private test executables; no properties,
libraries, app data, or caches are changed. Keep other workloads idle.
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import re
import shlex
import statistics
import subprocess
import tarfile
import time

CASES = {name: ['scimark', name, str(count)] for name, count in
         [('fft', 4096), ('sor', 256), ('lu', 1024), ('sparse', 2048), ('montecarlo', 32)]}
for group in ['ControlLoops', 'Reductions', 'IndirectAddressing']:
    for kind in ['flt', 'dbl']:
        CASES[group + '-' + kind] = [group + '-' + kind, '256', '17']
CASES.update({'bullet-fall': ['bullet', '1', '20'],
              'bullet-ragdolls': ['bullet', '3', '20'], 'lzma': ['lzma', '4']})
ENV = ['BERBERIS_MODE=lite-translate-or-interpret', 'BERBERIS_INTEGER_IR=1',
       'BERBERIS_PROFILING=0', 'BERBERIS_HOT_PROFILE_DIR=',
       'BERBERIS_FALLBACK_MONITOR=0', 'BERBERIS_CODE_CACHE=0',
       'BERBERIS_GEAR_SWITCH_THRESHOLD=1000', 'BERBERIS_MAX_REGION_INSNS=64',
       'BERBERIS_JIT_THRESHOLD=4']
LXC = ['lxc-attach', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '--']
NUMBER = re.compile(r'[-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?')


def parse(text):
    rows = []
    for index, body, end_index, elapsed, result in re.findall(
            r'BENCH_BEGIN (\d+)\n(.*?)BENCH_END (\d+) ([\d.]+) (\d+)', text, re.S):
        if int(index) != len(rows) or index != end_index or int(result) or float(elapsed) <= 0:
            raise ValueError('invalid benchmark iteration')
        lzma = re.search(r'^LZMA_TIME ([\d.]+) ([\d.]+)$', body, re.M)
        body = re.sub(r'^LZMA_TIME .*\n', '', body, flags=re.M).strip()
        if not body or not ('CHECK ' in body or 'Checksum' in body):
            raise ValueError('missing workload checksum')
        row = {'iteration': int(index), 'seconds': float(elapsed), 'output': body}
        if lzma:
            row.update(encode_seconds=float(lzma[1]), decode_seconds=float(lzma[2]))
        rows.append(row)
    if len(rows) != 3:
        raise ValueError(f'expected three completed iterations, found {len(rows)}')
    return rows


def compare(expected, actual, name):
    if re.search(r'(?i)\b(?:nan|inf|infinity)\b', expected + '\n' + actual):
        raise ValueError(f'{name}: nonfinite result')
    if NUMBER.sub('#', expected) != NUMBER.sub('#', actual):
        raise ValueError(f'{name}: nonnumeric output mismatch')
    a, b = NUMBER.findall(expected), NUMBER.findall(actual)
    if len(a) != len(b):
        raise ValueError(f'{name}: output length mismatch')
    # Printed scientific checksums are compared numerically. Compression must
    # be byte-identical; native/translated roundtrips also check every byte.
    tolerance = 1e-5 if name.endswith('-flt') or name.startswith('bullet-') else 1e-10
    if name == 'lzma':
        tolerance = 0
    for x, y in zip(a, b):
        if not math.isfinite(float(x)) or not math.isfinite(float(y)) or not math.isclose(
                float(x), float(y), rel_tol=tolerance, abs_tol=tolerance):
            raise ValueError(f'{name}: checksum mismatch {x} vs {y}')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--build', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--rounds', type=int, default=3)
    parser.add_argument('--cases', nargs='+', choices=CASES, default=list(CASES))
    parser.add_argument('--cpu-mask', default='1')
    parser.add_argument('--root-host', default='la64-root')
    parser.add_argument('--timeout', type=int, default=240)
    args = parser.parse_args()
    if args.rounds < 1 or args.timeout < 10 or not re.fullmatch(r'[0-9a-fA-F]+', args.cpu_mask):
        parser.error('positive rounds, timeout >= 10 and hexadecimal CPU mask required')
    args.output.mkdir(parents=True, exist_ok=False)
    build = json.loads((args.build / 'build.json').read_text())
    def remote(cmd, timeout=30, **kwargs):
        return subprocess.run(['ssh', '-o', 'ConnectTimeout=8', args.root_host, shlex.join(map(str, cmd))],
                              timeout=timeout, check=True, **kwargs)
    def read(cmd):
        return remote(cmd, text=True, capture_output=True).stdout.strip()
    if read(['lxc-info', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '-sH']) != 'RUNNING':
        raise RuntimeError('Waydroid must be running')
    boot = read(['cat', '/proc/sys/kernel/random/boot_id'])
    directory = '/data/local/tmp/native-translation-bench-' + str(time.time_ns())
    archive = args.output / 'executables.tar'
    with tarfile.open(archive, 'w') as tar:
        for name, digest in build['binaries'].items():
            arch, binary = name.split('/')
            path = args.build / arch / 'bin' / binary
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise RuntimeError('binary changed since build: ' + str(path))
            tar.add(path, arcname=name, recursive=False)
    with archive.open('rb') as stream:
        remote([*LXC, '/system/bin/sh', '-c', 'mkdir -p ' + shlex.quote(directory) +
                ' && tar -xf - -C ' + shlex.quote(directory)], stdin=stream)
    installed_hashes = read([*LXC, '/system/bin/sha256sum',
                             *[directory + '/' + name for name in build['binaries']]])
    for line in installed_hashes.splitlines():
        digest, path = line.split(maxsplit=1)
        name = path.removeprefix(directory + '/')
        if build['binaries'].get(name) != digest:
            raise RuntimeError('staged executable hash mismatch: ' + name)
    (args.output / 'staged-hashes.txt').write_text(installed_hashes + '\n')
    library_hash = read([*LXC, '/system/bin/sha256sum', '/system/lib64/libberberis_arm64.so'])
    properties = read([*LXC, '/system/bin/getprop'])
    (args.output / 'properties-before.txt').write_text(properties + '\n')
    for name, command in {
        'cpuinfo': ['cat', '/proc/cpuinfo'], 'load-before': ['cat', '/proc/loadavg'],
        'topology': ['lscpu'], 'processes-before': ['ps', '-eo', 'pid,comm,pcpu,args', '--sort=-pcpu'],
        'native-libraries': [*LXC, '/system/bin/linker64', '--list', directory + '/loongarch64/bullet'],
        'runner-libraries': [*LXC, '/system/bin/linker64', '--list', '/system/bin/berberis_program_runner_arm64'],
        'runtime-hashes': [*LXC, '/system/bin/sha256sum', '/system/bin/linker64',
                           '/system/bin/arm64/linker64', '/apex/com.android.runtime/lib64/bionic/libc.so',
                           '/system/lib64/arm64/libc.so', '/system/lib64/arm64/libm.so',
                           '/apex/com.android.runtime/lib64/bionic/libm.so'],
    }.items():
        (args.output / (name + '.txt')).write_text(read(command) + '\n')
    metadata = {'build': build, 'host_boot_id': boot, 'remote_directory': directory,
                'library_sha256': library_hash, 'cpu_mask': args.cpu_mask,
                'env': ENV, 'rounds': args.rounds, 'cases': {k: CASES[k] for k in args.cases},
                'started_at': time.strftime('%Y-%m-%dT%H:%M:%S%z')}
    (args.output / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
    all_rows, references, errors = [], {}, []
    for round_index in range(args.rounds):
        for name in args.cases:
            for arch in (['loongarch64', 'aarch64'] if round_index % 2 == 0 else ['aarch64', 'loongarch64']):
                # Prevent ordinary screen-idle freezing without changing timeout settings.
                read([*LXC, '/system/bin/input', 'keyevent', 'KEYCODE_WAKEUP'])
                binary, *params = CASES[name]
                command = ['timeout', '-k', '5', str(args.timeout), *LXC, '/system/bin/taskset', args.cpu_mask,
                           '/system/bin/env', *ENV]
                if arch == 'aarch64':
                    command += ['/system/bin/berberis_program_runner_arm64']
                command += [directory + '/' + arch + '/' + binary, *params]
                stem = f'{name}-{arch}-{round_index}'
                (args.output / (stem + '.command.json')).write_text(json.dumps(command) + '\n')
                print(f'round {round_index + 1}: {name} {arch}', flush=True)
                with (args.output / (stem + '.stdout')).open('w') as out, (args.output / (stem + '.stderr')).open('w') as err:
                    try:
                        remote(command, timeout=args.timeout + 15, stdout=out, stderr=err)
                        rows = parse((args.output / (stem + '.stdout')).read_text())
                        if name not in references:
                            if arch != 'loongarch64':
                                raise ValueError('missing native reference')
                            references[name] = rows[0]['output']
                        for row in rows:
                            compare(references[name], row['output'], name)
                            row.update(case=name, arch=arch, round=round_index)
                        all_rows.extend(rows)
                        print(f'  correct; first={rows[0]["seconds"]:.4f}s warm={rows[1]["seconds"]:.4f}/{rows[2]["seconds"]:.4f}s', flush=True)
                    except (subprocess.SubprocessError, ValueError) as exc:
                        errors.append({'run': stem, 'error': str(exc)})
                        print('  FAILED: ' + str(exc), flush=True)
                (args.output / 'rows.json').write_text(json.dumps(all_rows, indent=2) + '\n')
                (args.output / 'errors.json').write_text(json.dumps(errors, indent=2) + '\n')
    if read(['cat', '/proc/sys/kernel/random/boot_id']) != boot or read([
            *LXC, '/system/bin/sha256sum', '/system/lib64/libberberis_arm64.so']) != library_hash:
        raise RuntimeError('host or installed library changed during benchmark')
    final_properties = read([*LXC, '/system/bin/getprop'])
    (args.output / 'properties-after.txt').write_text(final_properties + '\n')
    before_berberis = [s for s in properties.splitlines() if s.startswith('[berberis.')]
    after_berberis = [s for s in final_properties.splitlines() if s.startswith('[berberis.')]
    if before_berberis != after_berberis:
        raise RuntimeError('Berberis properties changed during comparison')
    summary = {}
    for name in args.cases:
        values = {}
        for arch in ['loongarch64', 'aarch64']:
            rows = [r for r in all_rows if r['case'] == name and r['arch'] == arch]
            if len(rows) != args.rounds * 3:
                continue
            warm = [r['seconds'] for r in rows if r['iteration'] > 0]
            values[arch] = {'first_seconds': statistics.median(r['seconds'] for r in rows if r['iteration'] == 0),
                            'warm_seconds': statistics.median(warm), 'min_warm': min(warm), 'max_warm': max(warm)}
            if name == 'lzma':
                for key in ['encode_seconds', 'decode_seconds']:
                    values[arch][key] = statistics.median(r[key] for r in rows if r['iteration'] > 0)
        if len(values) == 2:
            values['slowdown'] = values['aarch64']['warm_seconds'] / values['loongarch64']['warm_seconds']
        summary[name] = values
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2), flush=True)
    return bool(errors)


if __name__ == '__main__':
    raise SystemExit(main())
