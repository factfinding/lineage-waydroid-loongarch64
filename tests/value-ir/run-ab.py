#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Run alternating isolated microbench comparisons. Read DEVICE.md first.

For feature attribution use the SAME executable as baseline and candidate,
with --disable-values-baseline. No global property writes.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shlex
import statistics
import subprocess
import time

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--candidate', required=True, type=Path)
p.add_argument('--baseline', required=True, type=Path)
p.add_argument('--output', required=True, type=Path)
p.add_argument('--rounds', type=int, default=5)
p.add_argument('--iterations', type=int, default=1000000)
p.add_argument('--benchmarks', nargs='+', default=[
    'ir_value_dead', 'ir_value_chain', 'ir_value_alias', 'ir_value_live',
    'ir_writeback_gpr', 'ir_writeback_memory', 'ir_fp_live', 'mixed'])
p.add_argument('--disable-general-baseline', action='store_true')
p.add_argument('--disable-expanded-baseline', action='store_true')
p.add_argument('--disable-values-baseline', action='store_true')
p.add_argument('--disable-extended-values-baseline', action='store_true')
p.add_argument('--disable-spans-baseline', action='store_true')
p.add_argument('--disable-guards-baseline', action='store_true')
p.add_argument('--disable-simd-baseline', action='store_true')
p.add_argument('--disable-state-baseline', action='store_true')
p.add_argument('--disable-writeback-baseline', action='store_true')
p.add_argument('--disable-fp-baseline', action='store_true')
p.add_argument('--max-regression-percent', type=float)
a = p.parse_args()
if a.rounds < 1 or a.iterations < 1:
    p.error('rounds and iterations must be positive')
a.output.mkdir(parents=True, exist_ok=False)
remote = '/data/local/tmp/value-ir-ab-' + str(time.time_ns())
lxc = ['lxc-attach', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '--']


def run(args, **kw):
    return subprocess.run(['ssh', 'la64-root', shlex.join([*lxc, *args])],
                          check=True, timeout=120, **kw)


run(['/system/bin/mkdir', '-m', '0700', remote])
meta = dict(remote=remote, rounds=a.rounds, cpu=0, iterations=a.iterations,
            benchmarks=a.benchmarks, disable_simd_baseline=a.disable_simd_baseline,
            disable_state_baseline=a.disable_state_baseline,
            disable_writeback_baseline=a.disable_writeback_baseline,
            disable_fp_baseline=a.disable_fp_baseline,
            disable_spans_baseline=a.disable_spans_baseline,
            disable_values_baseline=a.disable_values_baseline,
            disable_extended_values_baseline=a.disable_extended_values_baseline,
            disable_general_baseline=a.disable_general_baseline,
            disable_expanded_baseline=a.disable_expanded_baseline,
            disable_guards_baseline=a.disable_guards_baseline,
            max_regression_percent=a.max_regression_percent)
for name, src in [('baseline', a.baseline), ('candidate', a.candidate)]:
    target = remote + '/' + name
    with src.open('rb') as stream:
        run(['/system/bin/sh', '-c',
             'cat > ' + shlex.quote(target) + ' && chmod 0700 ' + shlex.quote(target)],
            stdin=stream)
    digest = hashlib.sha256(src.read_bytes()).hexdigest()
    actual = run(['/system/bin/sha256sum', target], capture_output=True, text=True)
    if actual.stdout.split()[0] != digest:
        raise RuntimeError('staged hash mismatch: ' + name)
    meta[name] = digest
(a.output / 'metadata.json').write_text(json.dumps(meta, indent=2) + '\n')

baseline_flags = []
if a.disable_general_baseline: baseline_flags += ['--no-general-optimizations']
if a.disable_expanded_baseline: baseline_flags += ['--no-expanded-optimizations']
if a.disable_values_baseline: baseline_flags += ['--no-value-ir']
if a.disable_extended_values_baseline: baseline_flags += ['--no-extended-value-ir']
if a.disable_spans_baseline: baseline_flags += ['--no-fp-spans']
if a.disable_guards_baseline: baseline_flags += ['--no-fp-guards']
if a.disable_simd_baseline:
    baseline_flags += ['--no-simd-ir']
if a.disable_state_baseline or a.disable_fp_baseline:
    baseline_flags += ['--no-fp-ir']
if a.disable_state_baseline or a.disable_writeback_baseline:
    baseline_flags += ['--no-deferred-writeback', '--no-recovery-snapshots']

rows = []
with (a.output / 'runs.jsonl').open('w') as log:
    for rnd in range(a.rounds):
        order = ['baseline', 'candidate'] if rnd % 2 == 0 else ['candidate', 'baseline']
        for name in a.benchmarks:
            for build in order:
                cmd = ['/system/bin/taskset', '1', '/system/bin/env',
                       'BERBERIS_CODE_CACHE=0', 'BERBERIS_FALLBACK_MONITOR=0',
                       'BERBERIS_PROFILING=0', remote + '/' + build,
                       '--benchmark', name, '--integer-ir', '--iterations',
                       str(a.iterations), '--compile-iterations', '300']
                if build == 'baseline':
                    cmd += baseline_flags
                result = run(cmd, text=True, capture_output=True)
                row = json.loads(result.stdout)
                row.update(build=build, round=rnd)
                rows.append(row)
                log.write(json.dumps(row) + '\n')
                log.flush()
        print('round', rnd + 1, 'complete', flush=True)

summary, regressions = [], []
for name in a.benchmarks:
    b = [r for r in rows if r['benchmark'] == name and r['build'] == 'baseline']
    c = [r for r in rows if r['benchmark'] == name and r['build'] == 'candidate']
    if {r['checksum'] for r in b} != {r['checksum'] for r in c}:
        raise RuntimeError('checksum mismatch: ' + name)
    bt = statistics.median(r['ns_per_guest'] for r in b)
    ct = statistics.median(r['ns_per_guest'] for r in c)
    row = dict(benchmark=name, baseline_ns=bt, candidate_ns=ct,
               change_percent=100 * (ct / bt - 1),
               baseline_bytes=b[0]['host_bytes'], candidate_bytes=c[0]['host_bytes'],
               baseline_compile_ns=statistics.median(
                   r['compile_batch_ns'] / r['compile_iterations'] for r in b),
               candidate_compile_ns=statistics.median(
                   r['compile_batch_ns'] / r['compile_iterations'] for r in c))
    summary.append(row)
    print(json.dumps(row), flush=True)
    if a.max_regression_percent is not None and row['change_percent'] > a.max_regression_percent:
        regressions.append(name)
(a.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
if regressions:
    raise SystemExit('execution regression gate failed: ' + ', '.join(regressions))
