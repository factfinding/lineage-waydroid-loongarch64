#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Exercise demand/secondary-entry persistent reuse across independent execs.

Read DEVICE.md first and run the full correctness suite. Uses only private
files; does not deploy, restart applications or change Android properties.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shlex
import subprocess
import time


def main():
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, default=root / (
        'lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/data/nativetest64/'
        'berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--root-host', default='la64-root')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    lxc = ['lxc-attach', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '--']

    def host(command, **kwargs):
        return subprocess.run(['ssh', '-o', 'ConnectTimeout=10', args.root_host,
                               shlex.join(command)], check=True, timeout=90, **kwargs)

    def read(command):
        return host(command, capture_output=True, text=True).stdout.strip()

    if read(['lxc-info', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '-sH']) != 'RUNNING':
        raise RuntimeError('Waydroid must be running')
    boot = read(['cat', '/proc/sys/kernel/random/boot_id'])
    remote = '/data/local/tmp/berberis-reuse-' + str(time.time_ns())
    target = remote + '/tests'
    with args.binary.open('rb') as stream:
        host([*lxc, '/system/bin/sh', '-c',
              f'mkdir -m 0700 {remote} && cat > {target} && chmod 0700 {target}'], stdin=stream)
    sha = hashlib.sha256(args.binary.read_bytes()).hexdigest()
    if read([*lxc, '/system/bin/sha256sum', target]).split()[0] != sha:
        raise RuntimeError('Staged binary hash differs')
    (args.output / 'metadata.json').write_text(json.dumps(dict(
        remote=remote, binary_sha256=sha, boot_id=boot), indent=2) + '\n')
    rows = []
    for name, prewarm, ahead, secondary in [
            ('demand-root', 0, 0, False), ('demand-secondary', 0, 0, True),
            ('preinstall', 1, 1, False)]:
        directory = remote + '/' + name
        host([*lxc, '/system/bin/mkdir', '-m', '0700', directory])
        env = ['BERBERIS_MODE=lite-translate-or-interpret', 'BERBERIS_INTEGER_IR=1',
               'BERBERIS_REGION_BUNDLES=1', 'BERBERIS_PROFILING=0',
               'BERBERIS_HOT_PROFILE_DIR=', 'BERBERIS_CODE_CACHE=1',
               'BERBERIS_CODE_CACHE_DIR=' + directory + '/cache',
               'BERBERIS_CODE_CACHE_EXEC_TEST=' + directory,
               'BERBERIS_CODE_CACHE_PREWARM=' + str(prewarm),
               'BERBERIS_CODE_CACHE_INSTALL_AHEAD=' + str(ahead)]
        if secondary:
            env.append('BERBERIS_CODE_CACHE_EXEC_SECONDARY=1')
        result = host([*lxc, '/system/bin/timeout', '60', '/system/bin/env', *env, target,
                       '--gtest_filter=PersistentCodeRuntime.ReusesOptimizedCodeAcrossExec'],
                      capture_output=True, text=True)
        (args.output / (name + '.log')).write_text(result.stdout + result.stderr)
        matches = re.findall(r'CACHE_EXEC (parent|child) pc=([0-9a-f]+) host=([0-9a-f]+) '
                             r'hits=(\d+) queued=(\d+) written=(\d+)', result.stdout)
        processes = {m[0]: m[1:] for m in matches}
        if set(processes) != {'parent', 'child'}:
            raise RuntimeError('Missing process reports')
        parent, child = processes['parent'], processes['child']
        if parent[0] == child[0] or parent[1] == child[1]:
            raise RuntimeError('Both guest and host relocation must change')
        if int(child[2]) < 1 or int(child[3]) or int(child[4]):
            raise RuntimeError('Warm process compiled instead of reusing persisted code')
        reports = [dict((key, int(value)) for key, value in re.findall(r'(\w+)=(\d+)', line))
                   for line in result.stdout.splitlines() if line.startswith('CACHE_REUSE ')]
        row = next(r for r in reports if r['child'])
        if secondary and not row['aliases']:
            raise RuntimeError('Secondary entry did not resolve its owning cache record')
        row.update(name=name, hits=int(child[2]), queued=int(child[3]), written=int(child[4]))
        rows.append(row)
        print(json.dumps(row), flush=True)
    if read(['cat', '/proc/sys/kernel/random/boot_id']) != boot:
        raise RuntimeError('Host rebooted')
    (args.output / 'results.json').write_text(json.dumps(rows, indent=2) + '\n')


if __name__ == '__main__':
    main()
