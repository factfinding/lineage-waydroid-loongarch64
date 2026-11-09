#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Run a small ARM64 ELF against an isolated monitoring-capable library.

Read DEVICE.md first. No deployment, app restart, or property changes.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shlex
import subprocess
import time


def main():
    workspace = Path(__file__).resolve().parents[3]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--library', type=Path, default=workspace / (
        'lineage-waydroid-23.2/out/target/product/waydroid_loongarch64/'
        'system/lib64/libberberis_arm64.so'))
    parser.add_argument('--root-host', default='la64-root')
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    clang = workspace / 'android-sdk/ndk/28.0.13004108/toolchains/llvm/prebuilt/linux-x86_64/bin/clang'
    guest = args.output / 'guest'
    subprocess.run([str(clang), '--target=aarch64-linux-android35', '-nostdlib', '-static',
                    '-Wl,-e,_start', str(Path(__file__).with_name('fixture.S')),
                    '-o', str(guest)], check=True, timeout=60)
    lxc = ['lxc-attach', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '--']

    def android(command, **kwargs):
        return subprocess.run(['ssh', '-o', 'ConnectTimeout=10', args.root_host,
                               shlex.join([*lxc, *command])], check=True, timeout=60, **kwargs)

    remote = '/data/local/tmp/berberis-fallback-check-' + str(time.time_ns())
    android(['/system/bin/mkdir', '-p', remote + '/lib', remote + '/profiles'])
    for local, target in ((guest, remote + '/guest'),
                          (args.library, remote + '/lib/libberberis_arm64.so')):
        with local.open('rb') as stream:
            android(['/system/bin/sh', '-c', f'cat > {shlex.quote(target)} && '
                     f'chmod 0755 {shlex.quote(target)}'], stdin=stream)
    for enabled in ('0', '1'):
        result = android(['/system/bin/timeout', '30', '/system/bin/env',
            'LD_LIBRARY_PATH=' + remote + '/lib', 'BERBERIS_MODE=lite-translate-or-interpret',
            'BERBERIS_CODE_CACHE=0', 'BERBERIS_INTEGER_IR=1',
            'BERBERIS_JIT_THRESHOLD=0', 'BERBERIS_GEAR_SWITCH_THRESHOLD=1',
            'BERBERIS_FALLBACK_MONITOR=' + enabled,
            'BERBERIS_FALLBACK_MONITOR_DIR=' + remote + '/profiles',
            '/system/bin/berberis_program_runner_arm64', remote + '/guest'], capture_output=True)
        (args.output / f'guest-{enabled}.log').write_bytes(result.stdout + result.stderr)
        print('Guest result/iteration count passed, monitor=' + enabled, flush=True)
    paths = android(['/system/bin/sh', '-c', f'echo {remote}/profiles/*.bin'],
                    capture_output=True, text=True).stdout.split()
    if len(paths) != 1:
        raise RuntimeError('Expected exactly one monitor file; off must create none')
    profile = args.output / 'profile.bin'
    profile.write_bytes(android(['/system/bin/cat', paths[0]], capture_output=True).stdout)
    script = workspace / 'lineage-waydroid-loongarch64/scripts/berberis-fallback-monitor.py'
    spec = importlib.util.spec_from_file_location('monitor', script)
    monitor = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(monitor)
    info, rows = monitor.read_profile(profile)
    unsupported, companion = rows[0x1e674001], rows.get(0x910006b5)
    if (unsupported['interpreted'] != 10000 or not unsupported['jit_rejections'] or
            not unsupported['cached_entries'] or companion is not None or
            info['dropped']):
        raise RuntimeError('Fallback counts or supported-companion classification failed')
    monitor.summarize([profile], args.output / 'report')
    metadata = dict(library=str(args.library.resolve()),
        sha256=hashlib.sha256(args.library.read_bytes()).hexdigest(), remote=remote,
        interpreted_frintx=unsupported['interpreted'], dropped=info['dropped'])
    (args.output / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
    print('Real dispatcher monitoring passed; installed library was not changed.')


if __name__ == '__main__':
    main()
