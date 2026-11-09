#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Control the live LoongArch interpreter monitor and export bounded histograms.

Read DEVICE.md before device operations. Does not restart apps, deploy binaries,
clear their data, or change JIT/cache settings. `report` is entirely offline.
"""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import shlex
import shutil
import struct
import subprocess
import tempfile

HEADER = struct.Struct('<8sIIQQQQ128s72s8s')  # v1, retained for old profiles
HEADER_V2 = struct.Struct('<8sIIQQQQ128s72sQQ56s')
RECORD = struct.Struct('<8Q')
CAPACITY = 16384
COUNTERS = ('interpreted', 'jit_rejections', 'cached_entries', 'cold_entries',
            'interpreter_only')


def cstring(value):
    return value.split(b'\0', 1)[0].decode('utf-8', errors='replace')


def read_profile(path):
    raw = path.read_bytes()
    if len(raw) < HEADER.size:
        raise ValueError(f'{path}: incomplete profile header')
    magic, version, capacity = struct.unpack_from('<8sII', raw)
    if (magic, version, capacity) == (b'BFBMON1\0', 1, CAPACITY):
        header = HEADER
        *fields, _ = header.unpack_from(raw)
        skipped = 0
    elif (magic, version, capacity) == (b'BFBMON2\0', 2, 65536):
        header = HEADER_V2
        if len(raw) < header.size:
            raise ValueError(f'{path}: incomplete profile header')
        *fields, _, skipped, _reserved = header.unpack_from(raw)
    else:
        raise ValueError(f'{path}: unsupported profile header')
    if len(raw) != header.size + RECORD.size * capacity:
        raise ValueError(f'{path}: incomplete or wrong-sized profile')
    magic, version, capacity, pid, uid, started, dropped, app, build = fields
    info = dict(app=cstring(app), build_id=cstring(build), pid=pid, uid=uid,
                started_ns=started, dropped=dropped, skipped=skipped,
                version=version, capacity=capacity, source=str(path))
    records = {}
    for offset in range(header.size, len(raw), RECORD.size):
        key, *values = RECORD.unpack_from(raw, offset)
        if key == 0 or key & (1 << 63):
            continue
        if key > 1 << 32 or key - 1 in records:
            raise ValueError(f'{path}: invalid or duplicate instruction key')
        records[key - 1] = dict(zip((*COUNTERS, 'example_pc', 'rejection_pc'), values))
    return info, records


def disassemble(words):
    mc = shutil.which('llvm-mc-20') or shutil.which('llvm-mc')
    objdump = shutil.which('llvm-objdump-20') or shutil.which('llvm-objdump')
    if not mc or not objdump:
        return {}, 'LLVM disassembler unavailable; raw words retained'
    with tempfile.TemporaryDirectory(prefix='berberis-opcodes-') as directory:
        obj = str(Path(directory) / 'opcodes.o')
        assembly = '.text\n' + ''.join(f'.inst 0x{word:08x}\n' for word in words)
        subprocess.run([mc, '-triple=aarch64', '-filetype=obj', '-o', obj],
                       input=assembly, text=True, check=True, capture_output=True)
        result = subprocess.run([objdump, '-d', '--no-show-raw-insn', obj],
                                check=True, capture_output=True, text=True)
    decoded = {}
    for line in result.stdout.splitlines():
        match = re.match(r'\s*([0-9a-f]+):\s+(.+)', line)
        if match:
            index = int(match[1], 16) // 4
            if index < len(words):
                decoded[words[index]] = match[2].strip()
    return decoded, subprocess.run([objdump, '--version'], text=True,
                                  capture_output=True, check=True).stdout.splitlines()[0]


def summarize(paths, output):
    # Re-exporting a cumulative process profile must not count it twice.
    processes = {}
    for path in paths:
        info, rows = read_profile(path)
        identity = (info['app'], info['build_id'], info['pid'], info['uid'], info['started_ns'])
        if identity not in processes:
            processes[identity] = (info, rows)
            continue
        old_info, old_rows = processes[identity]
        old_info['dropped'] = max(old_info['dropped'], info['dropped'])
        old_info['skipped'] = max(old_info['skipped'], info['skipped'])
        for word, row in rows.items():
            if word not in old_rows:
                old_rows[word] = row
            else:
                for counter in COUNTERS:
                    old_rows[word][counter] = max(old_rows[word][counter], row[counter])
    totals = {}
    for info, rows in processes.values():
        for word, row in rows.items():
            # Different translator builds are deliberately kept separate.
            key = (info['build_id'], word)
            aggregate = totals.setdefault(key, dict(opcode=f'0x{word:08x}',
                build_id=info['build_id'], apps=set(), examples=[], **dict.fromkeys(COUNTERS, 0)))
            aggregate['apps'].add(info['app'])
            for counter in COUNTERS:
                aggregate[counter] += row[counter]
            if len(aggregate['examples']) < 8:
                aggregate['examples'].append(dict(app=info['app'], pid=info['pid'],
                    pc=hex(row['example_pc']), rejection_pc=hex(row['rejection_pc'])))
    words = sorted({word for _, word in totals})
    decoded, decoder = disassemble(words)
    rows = []
    for (_, word), row in totals.items():
        row['apps'] = sorted(row['apps'])
        row['assembly'] = decoded.get(word, '<unknown>')
        row['evidence'] = ('jit_rejection' if row['jit_rejections'] else
                           'cached_interpreter_entry' if row['cached_entries'] else
                           'interpreter_only' if row['interpreter_only'] == row['interpreted'] else
                           'interpretation_without_rejection_evidence')
        rows.append(row)
    rows.sort(key=lambda r: (bool(r['jit_rejections'] or r['cached_entries']),
                            r['interpreted'], r['cached_entries']), reverse=True)
    report = dict(decoder=decoder,
                  disassembly_note='Decoded at synthetic addresses; PC-relative targets are not '
                                   'application addresses. Original PCs are in examples.',
                  processes=[info for info, _ in processes.values()],
                  dropped=sum(info['dropped'] for info, _ in processes.values()),
                  skipped=sum(info['skipped'] for info, _ in processes.values()),
                  admission_note='v2 admits rejection, cached batch-entry or interpreter-only '
                                 'evidence; counts start at admission and are lower bounds. '
                                 'Skipped cold/companion events are separate from evidence drops.',
                  instructions=rows)
    output.mkdir(parents=True, exist_ok=True)
    (output / 'report.json').write_text(json.dumps(report, indent=2, ensure_ascii=False) + '\n')
    with (output / 'instructions.csv').open('w', newline='') as stream:
        fields = ['build_id', 'opcode', 'assembly', *COUNTERS, 'evidence', 'apps']
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction='ignore')
        writer.writeheader()
        writer.writerows({**row, 'apps': ';'.join(row['apps'])} for row in rows)
    print(f'{len(processes)} process profiles, {len(rows)} opcode/build pairs, '
          f'{report["dropped"]} dropped evidence events, {report["skipped"]} skipped events. Report: {output / "report.json"}')
    for row in rows[:20]:
        print(f'{row["opcode"]} interpreted={row["interpreted"]} '
              f'cached-entry={row["cached_entries"]} rejected={row["jit_rejections"]} '
              f'{row["assembly"]}')
    return report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root-host', default='la64-root')
    sub = parser.add_subparsers(dest='command', required=True)
    start = sub.add_parser('start')
    start.add_argument('--package', help='Default: all ARM64 apps using Berberis')
    sub.add_parser('stop')
    collect = sub.add_parser('collect')
    collect.add_argument('--output', type=Path, required=True)
    report = sub.add_parser('report')
    report.add_argument('profiles', type=Path, nargs='+')
    report.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.command == 'report':
        summarize(args.profiles, args.output)
        return
    lxc = ['lxc-attach', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '--']

    def android(command):
        return subprocess.run(['ssh', '-o', 'ConnectTimeout=10', args.root_host,
                               shlex.join([*lxc, *command])],
                              check=True, capture_output=True, timeout=60).stdout

    if args.command == 'start':
        android(['/system/bin/grep', '-a', '-q', 'berberis.fallback_monitor',
                 '/system/lib64/libberberis_arm64.so'])
        value = args.package or '1'
        if len(value.encode()) >= 92 or (args.package and not re.fullmatch(r'[a-zA-Z0-9_.]+', value)):
            parser.error('Invalid package name or property value too long')
        android(['/system/bin/setprop', 'berberis.fallback_monitor', value])
        print('Monitor enabled for ' + (args.package or 'all ARM64 apps') +
              '; checked on the first/every 64 interpreter batches and on JIT rejection.')
        return
    if args.command == 'stop':
        android(['/system/bin/setprop', 'berberis.fallback_monitor', '0'])
        print('Monitor disabled at subsequent batch boundaries; files retained.')
        return
    args.output.mkdir(parents=True, exist_ok=False)
    raw = args.output / 'raw'
    raw.mkdir()
    paths = android(['/system/bin/sh', '-c',
        'for p in /data/user/*/*/code_cache/berberis-fallback/fallback-v[12]-*.bin '
        '/data/user_de/*/*/code_cache/berberis-fallback/fallback-v[12]-*.bin; do '
        '[ ! -f "$p" ] || echo "$p"; done']).decode().splitlines()
    copied = []
    errors = []
    for remote in paths:
        try:
            data = android(['/system/bin/cat', remote])
            local = raw / (hashlib.sha256(remote.encode()).hexdigest()[:16] + '.bin')
            local.write_bytes(data)
            read_profile(local)
            copied.append(local)
        except (ValueError, subprocess.SubprocessError) as error:
            errors.append(dict(path=remote, error=str(error)))
    metadata = dict(remote_paths=paths, errors=errors,
                    current_library=android(['/system/bin/sha256sum',
                        '/system/lib64/libberberis_arm64.so']).decode().strip(),
                    switch=android(['/system/bin/getprop', 'berberis.fallback_monitor']).decode().strip())
    (args.output / 'collection.json').write_text(json.dumps(metadata, indent=2) + '\n')
    if not copied:
        raise SystemExit('No valid profiles. Verify a monitoring-capable library is deployed, '
                         'the switch is enabled, and guest instructions have been interpreted.')
    summarize(copied, args.output)
    if errors:
        print(f'{len(errors)} unavailable/invalid profiles; see collection.json')


if __name__ == '__main__':
    main()
