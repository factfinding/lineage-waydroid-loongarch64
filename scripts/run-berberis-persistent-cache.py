#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Validate a staged persistent-code-cache test binary, without deployment.

Read DEVICE.md first. Waydroid must already be running. Runs the complete
correctness suite, then the opt-in fresh-exec fixture with a private cache.
Does not change system properties, restart Waydroid, or close applications.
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
    workspace = Path(__file__).resolve().parents[2]
    product = workspace / 'lineage-waydroid-23.2/out/target/product/waydroid_loongarch64'
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--binary', type=Path, default=product / (
        'data/nativetest64/berberis_runtime_arm64_loongarch64_tests/'
        'berberis_runtime_arm64_loongarch64_tests'))
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--root-host', default='la64-root')
    args = parser.parse_args()
    if not args.binary.is_file():
        parser.error('Build berberis_runtime_arm64_loongarch64_tests first')
    args.output.mkdir(parents=True, exist_ok=False)

    def host(command, **kwargs):
        return subprocess.run(
            ['ssh', '-o', 'ConnectTimeout=10', args.root_host, shlex.join(command)],
            check=True, timeout=120, **kwargs)

    def read(command):
        return host(command, text=True, capture_output=True).stdout.strip()

    lxc = ['lxc-attach', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '--']
    if read(['lxc-info', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '-sH']) != 'RUNNING':
        raise RuntimeError('Waydroid must be running')
    boot_id = read(['cat', '/proc/sys/kernel/random/boot_id'])
    remote = '/data/local/tmp/berberis-persistent-' + str(time.time_ns())
    target = remote + '/tests'
    shell = (f'mkdir -m 0700 {shlex.quote(remote)} && '
             f'mkdir -m 0700 {shlex.quote(remote + "/exec")} && '
             f'cat > {shlex.quote(target)} && chmod 0700 {shlex.quote(target)}')
    with args.binary.open('rb') as stream:
        host([*lxc, '/system/bin/sh', '-c', shell], stdin=stream)
    digest = hashlib.sha256(args.binary.read_bytes()).hexdigest()
    if read([*lxc, '/system/bin/sha256sum', target]).split()[0] != digest:
        raise RuntimeError('Transferred test binary hash does not match')
    metadata = {
        'binary': str(args.binary.resolve()), 'sha256': digest,
        'remote_directory': remote, 'host_boot_id': boot_id,
        'host_page_size': int(read(['getconf', 'PAGESIZE'])),
        'host_kernel': read(['uname', '-r']),
    }
    (args.output / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
    common = ['/system/bin/env', 'BERBERIS_MODE=lite-translate-or-interpret',
              'BERBERIS_INTEGER_IR=1', 'BERBERIS_PROFILING=0',
              'BERBERIS_HOT_PROFILE_DIR=']
    cases = [
        ('correctness.log', [*common, 'BERBERIS_CODE_CACHE=0', target, '--gtest_filter=*']),
        ('cross-exec.log', [*common, 'BERBERIS_CODE_CACHE=1',
                           'BERBERIS_CODE_CACHE_DIR=' + remote + '/exec/cache',
                           'BERBERIS_CODE_CACHE_EXEC_TEST=' + remote + '/exec',
                           target,
                           '--gtest_filter=PersistentCodeRuntime.ReusesOptimizedCodeAcrossExec']),
    ]
    for name, command in cases:
        print('Running ' + name, flush=True)
        with (args.output / name).open('w') as log:
            host([*lxc, '/system/bin/timeout', '-s', 'KILL', '90', *command],
                 stdout=log, stderr=subprocess.STDOUT)
    execution = (args.output / 'cross-exec.log').read_text()
    matches = re.findall(
        r'CACHE_EXEC (parent|child) pc=([0-9a-f]+) host=([0-9a-f]+) '
        r'hits=(\d+) queued=(\d+) written=(\d+)', execution)
    records = {row[0]: row[1:] for row in matches}
    if set(records) != {'parent', 'child'}:
        raise RuntimeError('Cross-exec fixture did not report both processes')
    parent, child = records['parent'], records['child']
    if parent[0] == child[0] or parent[1] == child[1]:
        raise RuntimeError('Guest and host addresses must both change across exec')
    if int(parent[4]) < 1 or int(child[2]) < 1 or int(child[3]) != 0:
        raise RuntimeError('Child did not reuse persisted code without compilation')
    if read(['cat', '/proc/sys/kernel/random/boot_id']) != boot_id:
        raise RuntimeError('Host rebooted during validation')
    print('Correctness and cross-exec relocation passed. Logs: ' + str(args.output))


if __name__ == '__main__':
    main()
