#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Compare bounded region bundles using the opt-in runtime call workload.

Read DEVICE.md and run the correctness suite first. Uses private device files,
changes no properties and leaves applications running. Measures thread CPU time
and persistent write admission; this synthetic workload is not a game FPS test.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import statistics
import subprocess
import time


def main():
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, default=root / (
        'lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/data/nativetest64/'
        'berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--rounds', type=int, default=5)
    parser.add_argument('--root-host', default='la64-root')
    args = parser.parse_args()
    if args.rounds < 1:
        parser.error('rounds must be positive')
    args.output.mkdir(parents=True, exist_ok=False)
    lxc = ['lxc-attach', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '--']

    def host(command, **kwargs):
        return subprocess.run(['ssh', '-o', 'ConnectTimeout=10', args.root_host,
                               shlex.join(command)], check=True, timeout=120, **kwargs)

    def read(command):
        return host(command, text=True, capture_output=True).stdout.strip()

    if read(['lxc-info', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '-sH']) != 'RUNNING':
        raise RuntimeError('Waydroid must be running')
    boot = read(['cat', '/proc/sys/kernel/random/boot_id'])
    remote = '/data/local/tmp/berberis-bundle-bench-' + str(time.time_ns())
    target = remote + '/tests'
    shell = f'mkdir -m 0700 {remote} && cat > {target} && chmod 0700 {target}'
    with args.binary.open('rb') as stream:
        host([*lxc, '/system/bin/sh', '-c', shell], stdin=stream)
    digest = hashlib.sha256(args.binary.read_bytes()).hexdigest()
    if read([*lxc, '/system/bin/sha256sum', target]).split()[0] != digest:
        raise RuntimeError('Staged binary hash differs')
    (args.output / 'metadata.json').write_text(json.dumps(dict(
        remote=remote, sha256=digest, boot_id=boot, rounds=args.rounds), indent=2) + '\n')
    rows = []
    for turn in range(args.rounds):
        for enabled in ([0, 1] if turn % 2 == 0 else [1, 0]):
            directory = remote + f'/run-{turn}-{enabled}'
            host([*lxc, '/system/bin/mkdir', '-m', '0700', directory])
            command = [*lxc, '/system/bin/timeout', '90', '/system/bin/taskset', '1',
                       '/system/bin/env', 'BERBERIS_MODE=lite-translate-or-interpret',
                       'BERBERIS_INTEGER_IR=1', 'BERBERIS_PROFILING=0',
                       'BERBERIS_HOT_PROFILE_DIR=', 'BERBERIS_REGION_BUNDLES=' + str(enabled),
                       'BERBERIS_GEAR_SWITCH_THRESHOLD=1000', 'BERBERIS_MAX_REGION_INSNS=64',
                       'BERBERIS_JIT_THRESHOLD=4', 'BERBERIS_CODE_CACHE=1',
                       'BERBERIS_CODE_CACHE_DIR=' + directory + '/cache',
                       'BERBERIS_BUNDLE_BENCH_DIR=' + directory,
                       target, '--gtest_filter=PersistentCodeRuntime.RegionBundleCallWorkload']
            result = read(command)
            (args.output / f'run-{turn}-{enabled}.log').write_text(result + '\n')
            match = re.search(r'^BUNDLE_BENCH (.*)$', result, re.M)
            if not match:
                raise RuntimeError('Workload did not report results')
            row = {key: int(value) for key, value in re.findall(r'(\w+)=(\d+)', match[1])}
            row['round'] = turn
            rows.append(row)
            print(json.dumps(row), flush=True)
    summary = {str(enabled): {key: statistics.median(row[key] for row in rows
               if row['enabled'] == enabled) for key in rows[0] if key not in ('round', 'enabled')}
               for enabled in [0, 1]}
    (args.output / 'results.json').write_text(json.dumps(dict(rows=rows, median=summary), indent=2) + '\n')
    if read(['cat', '/proc/sys/kernel/random/boot_id']) != boot:
        raise RuntimeError('Host rebooted during validation')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
