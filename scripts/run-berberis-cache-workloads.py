#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Compare persistent caches using isolated Native Bridge libraries.

Read DEVICE.md first. Run the correctness suite before this performance test.
Does not deploy a library, change properties, or close applications. Every run
checks ARM64 results against an independent reference. Cold and warm processes
have distinct cache directories; old/new formats never share a directory.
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


def main():
    workspace = Path(__file__).resolve().parents[2]
    source = workspace / 'lineage-waydroid-loongarch64/tests/berberis-workloads'
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--rounds', type=int, default=5)
    parser.add_argument('--iterations', type=int, default=2000)
    parser.add_argument('--cpu-mask', default='1')
    parser.add_argument('--root-host', default='la64-root')
    parser.add_argument('--clang', type=Path, default=workspace / (
        'android-sdk/ndk/28.0.13004108/toolchains/llvm/prebuilt/linux-x86_64/bin/clang'))
    args = parser.parse_args()
    if args.rounds < 1 or not 1 <= args.iterations <= 1000000:
        parser.error('positive rounds and 1..1000000 iterations required')
    args.output.mkdir(parents=True, exist_ok=False)
    spec = importlib.util.spec_from_file_location('reference', source / 'reference.py')
    reference = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(reference)
    expected = reference.expected_results()

    def local(command, **kwargs):
        return subprocess.run([str(x) for x in command], check=True, timeout=90, **kwargs)

    guest, native = args.output / 'guest', args.output / 'native'
    local([args.clang, '--target=aarch64-linux-android35', '-O2', '-ffp-contract=off',
           '-ffreestanding', '-fno-builtin', '-fno-stack-protector', '-mno-outline-atomics',
           '-nostdlib', '-static', '-Wl,-e,_start', '-Wl,--build-id=none',
           source / 'workloads.c', source / 'entry_arm64.S', '-o', guest])
    local(['cc', '-O2', '-ffp-contract=off', '-DWORKLOAD_NATIVE_REFERENCE',
           source / 'workloads.c', '-o', native])

    def check(row, name):
        if row['workload'] != name or row['checksum'] != expected[name] or row['errors']:
            raise RuntimeError(f'Incorrect result: {row}')
        if min(row['elapsed_ns'], row['first_ns'], row['warmup_ns']) <= 0:
            raise RuntimeError(f'Invalid timing: {row}')

    for index, name in enumerate(reference.NAMES):
        row = json.loads(local([native, index, 1], text=True, capture_output=True).stdout)
        check(row, name)
    lxc = ['lxc-attach', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '--']

    def host(command, **kwargs):
        return local(['ssh', '-o', 'ConnectTimeout=10', args.root_host,
                      shlex.join(command)], **kwargs)

    def read(command):
        return host(command, text=True, capture_output=True).stdout

    if read(['lxc-info', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '-sH']).strip() != 'RUNNING':
        raise RuntimeError('Waydroid must be running and visible')
    boot = read(['cat', '/proc/sys/kernel/random/boot_id']).strip()
    if read(['getconf', 'PAGESIZE']).strip() != '4096':
        raise RuntimeError('This fixture requires the validated 4 KiB host kernel')
    remote = '/data/local/tmp/berberis-cache-workloads-' + str(time.time_ns())
    files = {'guest': guest, 'baseline/libberberis_arm64.so': args.baseline,
             'candidate/libberberis_arm64.so': args.candidate}
    for name, path in files.items():
        dest = remote + '/' + name
        shell = (f'mkdir -p {shlex.quote(str(Path(dest).parent))} && '
                 f'cat > {shlex.quote(dest)} && chmod 0755 {shlex.quote(dest)}')
        with path.open('rb') as stream:
            host([*lxc, '/system/bin/sh', '-c', shell], stdin=stream)
    for variant in ['baseline', 'candidate']:
        selected = read([*lxc, '/system/bin/env', 'LD_LIBRARY_PATH=' + remote + '/' + variant,
                         '/system/bin/linker64', '--list', '/system/bin/berberis_program_runner_arm64'])
        (args.output / (variant + '-libraries.txt')).write_text(selected)
        if remote + '/' + variant + '/libberberis_arm64.so' not in selected:
            raise RuntimeError('The isolated Native Bridge library was not selected')
    metadata = {'remote_directory': remote, 'host_boot_id': boot, 'rounds': args.rounds,
                'iterations': args.iterations, 'cpu_mask': args.cpu_mask,
                'warmup_calls': 1100,
                'sha256': {name: hashlib.sha256(path.read_bytes()).hexdigest()
                           for name, path in files.items()}}
    (args.output / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')

    def execute(index, variant, diagnostic=False):
        library, mode = variant.split('_')
        directory = remote + '/cache-' + library
        if mode == 'cold':
            directory = remote + '/cold-' + str(time.time_ns())
        command = ['/system/bin/taskset', args.cpu_mask, '/system/bin/env',
                   'LD_LIBRARY_PATH=' + remote + '/' + library,
                   'BERBERIS_MODE=lite-translate-or-interpret', 'BERBERIS_INTEGER_IR=1',
                   'BERBERIS_PROFILING=' + ('1' if diagnostic else '0'),
                   'BERBERIS_HOT_PROFILE_DIR=', 'BERBERIS_GEAR_SWITCH_THRESHOLD=1000',
                   'BERBERIS_MAX_REGION_INSNS=64', 'BERBERIS_JIT_THRESHOLD=4',
                   'BERBERIS_CODE_CACHE=' + ('0' if mode == 'off' else '1'),
                   'BERBERIS_CODE_CACHE_DIR=' + directory,
                   'BERBERIS_CODE_CACHE_DISK_MB=128', 'BERBERIS_CODE_CACHE_MEMORY_MB=16',
                   'BERBERIS_CODE_CACHE_PREWARM=1',
                   '/system/bin/berberis_program_runner_arm64', remote + '/guest',
                   str(index), str(args.iterations)]
        if diagnostic:
            shell = (shlex.join(command) + ' &\npid=$!\nwait "$pid"\nstatus=$?\n'
                     'echo CACHE_DIAG_PID=$pid\n'
                     '/system/bin/logcat -d -v brief --pid=$pid -s berberis:D\nexit "$status"')
            result = read(['timeout', '75', *lxc, '/system/bin/sh', '-c', shell])
            if 'persistent-hit' not in result and 'persistent-preinstall' not in result:
                raise RuntimeError(f'No warm cache hit observed: {variant} {reference.NAMES[index]}')
            return result
        result = read(['timeout', '75', *lxc, *command])
        row = json.loads(result)
        check(row, reference.NAMES[index])
        return row

    for index, name in enumerate(reference.NAMES):
        for variant in ['baseline_warm', 'candidate_warm']:
            row = execute(index, variant)
            (args.output / f'{name}-{variant}-populate.json').write_text(json.dumps(row) + '\n')
    for index, name in enumerate(reference.NAMES):
        for variant in ['baseline_warm', 'candidate_warm']:
            log = execute(index, variant, diagnostic=True)
            (args.output / f'{name}-{variant}-diagnostic.log').write_text(log)
    print('Both cache versions populated; all eight families confirm subsequent-process hits.', flush=True)
    variants = ['baseline_off', 'candidate_off', 'baseline_warm', 'candidate_warm',
                'baseline_cold', 'candidate_cold']
    rows = []
    for turn in range(args.rounds):
        for index, name in enumerate(reference.NAMES):
            for variant in (variants if turn % 2 == 0 else variants[::-1]):
                row = execute(index, variant)
                row.update(variant=variant, round=turn)
                rows.append(row)
                (args.output / f'{name}-{variant}-{turn}.json').write_text(json.dumps(row) + '\n')
            print(f'{turn + 1}/{args.rounds}: {name} correct', flush=True)
    if read(['cat', '/proc/sys/kernel/random/boot_id']).strip() != boot:
        raise RuntimeError('Host rebooted during testing')
    summary = {}
    for name in reference.NAMES:
        values = {}
        for variant in variants:
            group = [r for r in rows if r['workload'] == name and r['variant'] == variant]
            values[variant] = {key: statistics.median(r[key] for r in group)
                               for key in ['first_ns', 'warmup_ns', 'elapsed_ns', 'cpu_us', 'maxrss_kb']}
            values[variant]['elapsed_min_ns'] = min(r['elapsed_ns'] for r in group)
            values[variant]['elapsed_max_ns'] = max(r['elapsed_ns'] for r in group)
        for label, new, old in [('off_regression', 'candidate_off', 'baseline_off'),
                                ('warm_vs_v1', 'candidate_warm', 'baseline_warm'),
                                ('warm_vs_off', 'candidate_warm', 'candidate_off'),
                                ('cold_vs_v1', 'candidate_cold', 'baseline_cold'),
                                ('cold_vs_off', 'candidate_cold', 'candidate_off')]:
            values[label] = {key + '_percent': 100 * (values[new][key] / values[old][key] - 1)
                             for key in ['first_ns', 'warmup_ns', 'elapsed_ns']}
        summary[name] = values
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))
    # Preserve/report cold and warm tradeoffs separately. Only unchanged,
    # cache-disabled steady execution is used as the automatic regression gate.
    return int(any(v['off_regression']['elapsed_ns_percent'] > 3 for v in summary.values()))


if __name__ == '__main__':
    raise SystemExit(main())
