#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Compare two isolated Native Bridge libraries on compiler-generated ARM64 kernels.

Does not deploy either library or change persistent device properties. Read
DEVICE.md first. Keep the container running and other applications idle.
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

ROOT = Path(__file__).resolve().parents[1]
WORKSPACE = ROOT.parent
SOURCE = ROOT / 'tests/berberis-workloads'
spec = importlib.util.spec_from_file_location('workload_reference', SOURCE / 'reference.py')
reference = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reference)


def run(args, **kwargs):
    return subprocess.run([str(a) for a in args], check=True, text=True,
                          capture_output=True, timeout=60, **kwargs).stdout


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--candidate', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--clang', type=Path, default=WORKSPACE / 'android-sdk/ndk/28.0.13004108/toolchains/llvm/prebuilt/linux-x86_64/bin/clang')
    parser.add_argument('--rounds', type=int, default=5)
    parser.add_argument('--iterations', type=int, default=1000)
    parser.add_argument('--cpu-mask', default='1')
    parser.add_argument('--root-host', default='la64-root')
    args = parser.parse_args()
    if args.rounds < 1 or not 1 <= args.iterations <= 1000000:
        parser.error('positive rounds and 1..1000000 iterations required')
    args.output.mkdir(parents=True, exist_ok=False)
    guest, native = args.output / 'workloads-arm64', args.output / 'workloads-native'
    run([args.clang, '--target=aarch64-linux-android35', '-O2', '-ffp-contract=off',
         '-ffreestanding', '-fno-builtin', '-fno-stack-protector', '-mno-outline-atomics',
         '-nostdlib', '-static', '-Wl,-e,_start', '-Wl,--build-id=none',
         SOURCE / 'workloads.c', SOURCE / 'entry_arm64.S', '-o', guest])
    run(['cc', '-O2', '-ffp-contract=off', '-DWORKLOAD_NATIVE_REFERENCE',
         SOURCE / 'workloads.c', '-o', native])
    expected = reference.expected_results()
    def check(row, name):
        if row['workload'] != name or row['checksum'] != expected[name] or row['errors']:
            raise RuntimeError(f'incorrect workload result: {row}, expected {expected[name]}')
        if row['elapsed_ns'] <= 0 or row['first_ns'] <= 0:
            raise RuntimeError(f'invalid timing: {row}')
    native_rows = []
    for index, name in enumerate(reference.NAMES):
        row = json.loads(run([native, index, 1]))
        check(row, name)
        native_rows.append(row)
    (args.output / 'native.json').write_text(json.dumps(native_rows, indent=2) + '\n')
    def remote(command):
        return run(['ssh', '-o', 'ConnectTimeout=8', args.root_host, shlex.join(command)])
    lxc = ['lxc-attach', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '--']
    if remote(['lxc-info', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '-sH']).strip() != 'RUNNING':
        raise RuntimeError('Waydroid must be running and visible before the benchmark')
    boot_id = remote(['cat', '/proc/sys/kernel/random/boot_id']).strip()
    if remote(['getconf', 'PAGESIZE']).strip() != '4096':
        raise RuntimeError('This ARM64 workload comparison requires the validated 4 KiB host')
    directory = '/data/local/tmp/berberis-workloads-' + str(time.time_ns())
    files = {'workloads-arm64': guest, 'baseline/libberberis_arm64.so': args.baseline,
             'candidate/libberberis_arm64.so': args.candidate}
    for name, local in files.items():
        dest = directory + '/' + name
        shell = 'mkdir -p ' + shlex.quote(str(Path(dest).parent)) + ' && cat > ' + shlex.quote(dest) + ' && chmod 0755 ' + shlex.quote(dest)
        with local.open('rb') as stream:
            subprocess.run(['ssh', '-o', 'ConnectTimeout=8', args.root_host,
                            shlex.join(['timeout', '50', *lxc, '/system/bin/sh', '-c', shell])],
                           stdin=stream, check=True, timeout=60)
    for variant in ['baseline', 'candidate']:
        libraries = remote([*lxc, '/system/bin/env', 'LD_LIBRARY_PATH=' + directory + '/' + variant,
                            '/system/bin/linker64', '--list', '/system/bin/berberis_program_runner_arm64'])
        (args.output / (variant + '-libraries.txt')).write_text(libraries)
        if directory + '/' + variant + '/libberberis_arm64.so' not in libraries:
            raise RuntimeError('The isolated library was not selected: ' + libraries)
    metadata = {'host_boot_id': boot_id, 'remote_directory': directory,
                'baseline_sha256': sha(args.baseline), 'candidate_sha256': sha(args.candidate),
                'guest_sha256': sha(guest), 'rounds': args.rounds, 'iterations': args.iterations,
                'cpu_mask': args.cpu_mask, 'warmup_calls': 1100,
                'integer_ir': True, 'profiling': False, 'hot_journal': False,
                'fallback_monitor': False, 'code_cache': False}
    (args.output / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
    rows = []
    for iteration in range(args.rounds):
        for index, name in enumerate(reference.NAMES):
            for variant in (['baseline', 'candidate'] if iteration % 2 == 0 else ['candidate', 'baseline']):
                # Wake without toggling the screen; no persistent timeout change.
                remote([*lxc, '/system/bin/input', 'keyevent', 'KEYCODE_WAKEUP'])
                command = ['timeout', '50', *lxc, '/system/bin/taskset', args.cpu_mask,
                           '/system/bin/env', 'LD_LIBRARY_PATH=' + directory + '/' + variant,
                           'BERBERIS_MODE=lite-translate-or-interpret', 'BERBERIS_INTEGER_IR=1',
                           'BERBERIS_PROFILING=0', 'BERBERIS_HOT_PROFILE_DIR=',
                           'BERBERIS_FALLBACK_MONITOR=0', 'BERBERIS_CODE_CACHE=0',
                           'BERBERIS_GEAR_SWITCH_THRESHOLD=1000', 'BERBERIS_MAX_REGION_INSNS=64',
                           'BERBERIS_JIT_THRESHOLD=4',
                           '/system/bin/berberis_program_runner_arm64', directory + '/workloads-arm64',
                           str(index), str(args.iterations)]
                data = remote(command)
                (args.output / f'{name}-{variant}-{iteration}.json').write_text(data)
                row = json.loads(data)
                check(row, name)
                row.update(variant=variant, round=iteration)
                rows.append(row)
            print(f'round {iteration + 1}/{args.rounds}: {name} correct', flush=True)
    if remote(['cat', '/proc/sys/kernel/random/boot_id']).strip() != boot_id:
        raise RuntimeError('Host rebooted during comparison')
    summary = {}
    for name in reference.NAMES:
        values = {}
        for variant in ['baseline', 'candidate']:
            group = [r for r in rows if r['workload'] == name and r['variant'] == variant]
            values[variant] = {key: statistics.median(r[key] for r in group)
                               for key in ['first_ns', 'elapsed_ns', 'cpu_us', 'maxrss_kb']}
            values[variant]['min_elapsed_ns'] = min(r['elapsed_ns'] for r in group)
            values[variant]['max_elapsed_ns'] = max(r['elapsed_ns'] for r in group)
        values['steady_change_percent'] = 100 * (values['candidate']['elapsed_ns'] / values['baseline']['elapsed_ns'] - 1)
        values['first_change_percent'] = 100 * (values['candidate']['first_ns'] / values['baseline']['first_ns'] - 1)
        summary[name] = values
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2))
    # Preserve all raw evidence on a failed gate. First invocation is reported,
    # not given a universal limit: tiny cold cases include timer/JIT setup noise.
    return 1 if any(v['steady_change_percent'] > 3 for v in summary.values()) else 0


if __name__ == '__main__':
    raise SystemExit(main())
