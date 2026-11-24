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
# Instruction-class microbenchmarks (insnmix_driver.c), one case per kernel.
INSNMIX = ['int_alu', 'int_mul', 'int_div', 'bitfield', 'branch', 'select', 'constants',
           'load_store', 'load_indexed', 'load_pair', 'fp_add_mul', 'fp_fma', 'fp_div_sqrt',
           'fp_compare', 'fp_convert', 'vec_float', 'vec_int', 'atomic', 'call',
           'call_recursive', 'call_indirect', 'switch', 'libc_memcpy', 'libm', 'syscall']
CASES.update({'mix-' + k: ['insnmix', k, '1'] for k in INSNMIX})
ENV = ['BERBERIS_MODE=lite-translate-or-interpret', 'BERBERIS_INTEGER_IR=1',
       'BERBERIS_PROFILING=0', 'BERBERIS_HOT_PROFILE_DIR=',
       'BERBERIS_FALLBACK_MONITOR=0', 'BERBERIS_CODE_CACHE=0',
       'BERBERIS_GEAR_SWITCH_THRESHOLD=1000', 'BERBERIS_JIT_THRESHOLD=4']
# Variant name -> (architecture, extra environment). 'native' is the reference
# and must stay first. Translated variants pin the backend explicitly instead
# of inheriting berberis.unified_native from the running system.
VARIANTS = {'native': ('loongarch64', []),
            'lite': ('aarch64', ['BERBERIS_UNIFIED_NATIVE=0']),
            'unified': ('aarch64', ['BERBERIS_UNIFIED_NATIVE=1']),
            # Private candidate library staged in /data/local/tmp/tg-fix1; the
            # installed system library is not touched.
            'fix1': ('aarch64', ['BERBERIS_UNIFIED_NATIVE=1',
                                 'LD_LIBRARY_PATH=/data/local/tmp/tg-fix1']),
            'nfp': ('aarch64', ['BERBERIS_UNIFIED_NATIVE=1', 'BERBERIS_NATIVE_FP=1',
                                'LD_LIBRARY_PATH=/data/local/tmp/tg-nfp']),
            'lazy': ('aarch64', ['BERBERIS_UNIFIED_NATIVE=1', 'BERBERIS_NATIVE_FP=1',
                                 'BERBERIS_LAZY_FPSR=1', 'LD_LIBRARY_PATH=/data/local/tmp/tg-lazy']),
            'conv': ('aarch64', ['BERBERIS_UNIFIED_NATIVE=1', 'BERBERIS_NATIVE_FP=1',
                                 'BERBERIS_LAZY_FPSR=1', 'LD_LIBRARY_PATH=/data/local/tmp/tg-conv']),
            'fms': ('aarch64', ['BERBERIS_UNIFIED_NATIVE=1', 'BERBERIS_NATIVE_FP=1',
                                'BERBERIS_LAZY_FPSR=1', 'LD_LIBRARY_PATH=/data/local/tmp/tg-fms']),
            'b3': ('aarch64', ['BERBERIS_UNIFIED_NATIVE=1', 'BERBERIS_NATIVE_FP=1',
                               'BERBERIS_LAZY_FPSR=1', 'LD_LIBRARY_PATH=/data/local/tmp/tg-b3']),
            # Experiment-only library: skips per-op FPSR (wrong FPSR), bounds lazy FPSR.
            'skipfpsr': ('aarch64', ['BERBERIS_UNIFIED_NATIVE=1', 'BERBERIS_NATIVE_FP=1',
                                     'BERBERIS_EXPERIMENT_SKIP_FPSR=1',
                                     'LD_LIBRARY_PATH=/data/local/tmp/tg-skip']),
            # Installed library with the production switches pinned (the system
            # properties enable them persistently since 2026-11-11).
            'cur': ('aarch64', ['BERBERIS_UNIFIED_NATIVE=1', 'BERBERIS_NATIVE_FP=1',
                                'BERBERIS_LAZY_FPSR=1', 'BERBERIS_HOST_MASK_CACHE=1']),
            # One candidate library in /data/local/tmp/tg-cand; the variants
            # differ only in the 2026-11-13 switches (all off = control).
            'cand': ('aarch64', ['BERBERIS_UNIFIED_NATIVE=1', 'BERBERIS_NATIVE_FP=1',
                                 'BERBERIS_LAZY_FPSR=1', 'BERBERIS_HOST_MASK_CACHE=1',
                                 'BERBERIS_FP_RESULT_INSERT=0', 'BERBERIS_FPCR_FLAG=0',
                                 'BERBERIS_LBT_ACROSS_FP=0',
                                 'LD_LIBRARY_PATH=/data/local/tmp/tg-cand']),
            'insert': ('aarch64', ['BERBERIS_UNIFIED_NATIVE=1', 'BERBERIS_NATIVE_FP=1',
                                   'BERBERIS_LAZY_FPSR=1', 'BERBERIS_HOST_MASK_CACHE=1',
                                   'BERBERIS_FP_RESULT_INSERT=1', 'BERBERIS_FPCR_FLAG=0',
                                   'BERBERIS_LBT_ACROSS_FP=0',
                                   'LD_LIBRARY_PATH=/data/local/tmp/tg-cand']),
            'insflag': ('aarch64', ['BERBERIS_UNIFIED_NATIVE=1', 'BERBERIS_NATIVE_FP=1',
                                    'BERBERIS_LAZY_FPSR=1', 'BERBERIS_HOST_MASK_CACHE=1',
                                    'BERBERIS_FP_RESULT_INSERT=1', 'BERBERIS_FPCR_FLAG=1',
                                    'BERBERIS_LBT_ACROSS_FP=0',
                                    'LD_LIBRARY_PATH=/data/local/tmp/tg-cand']),
            'all': ('aarch64', ['BERBERIS_UNIFIED_NATIVE=1', 'BERBERIS_NATIVE_FP=1',
                                'BERBERIS_LAZY_FPSR=1', 'BERBERIS_HOST_MASK_CACHE=1',
                                'BERBERIS_FP_RESULT_INSERT=1', 'BERBERIS_FPCR_FLAG=1',
                                'BERBERIS_LBT_ACROSS_FP=1',
                                'LD_LIBRARY_PATH=/data/local/tmp/tg-cand'])}
# Production switches since 2026-11-13 22:20 (library a52088ba), pinned.
PRODUCTION_20261113 = ['BERBERIS_UNIFIED_NATIVE=1', 'BERBERIS_NATIVE_FP=1',
                       'BERBERIS_LAZY_FPSR=1', 'BERBERIS_HOST_MASK_CACHE=1',
                       'BERBERIS_FP_RESULT_INSERT=1', 'BERBERIS_FPCR_FLAG=1',
                       'BERBERIS_LBT_ACROSS_FP=1']
VARIANTS.update({
    'cur2': ('aarch64', PRODUCTION_20261113),
    # Register allocation candidate in /data/local/tmp/tg-ra: both switches
    # off (control), spill slot coalescing, callee-saved GPRs, and both.
    'racand': ('aarch64', PRODUCTION_20261113 + ['BERBERIS_SPILL_SLOT_COALESCING=0',
                                                 'BERBERIS_CALLEE_SAVED_GPRS=0',
                                                 'LD_LIBRARY_PATH=/data/local/tmp/tg-ra']),
    'coal': ('aarch64', PRODUCTION_20261113 + ['BERBERIS_SPILL_SLOT_COALESCING=1',
                                               'BERBERIS_CALLEE_SAVED_GPRS=0',
                                               'LD_LIBRARY_PATH=/data/local/tmp/tg-ra']),
    'callee': ('aarch64', PRODUCTION_20261113 + ['BERBERIS_SPILL_SLOT_COALESCING=0',
                                                 'BERBERIS_CALLEE_SAVED_GPRS=1',
                                                 'LD_LIBRARY_PATH=/data/local/tmp/tg-ra']),
    'ra': ('aarch64', PRODUCTION_20261113 + ['BERBERIS_SPILL_SLOT_COALESCING=1',
                                             'BERBERIS_CALLEE_SAVED_GPRS=1',
                                             'LD_LIBRARY_PATH=/data/local/tmp/tg-ra']),
    # Special-FPCR fallback candidate in /data/local/tmp/tg-fz (2026-11-14).
    'fzoff': ('aarch64', PRODUCTION_20261113 + ['BERBERIS_FP_SPECIAL_FALLBACK=0',
                                                'LD_LIBRARY_PATH=/data/local/tmp/tg-fz']),
    'fzon': ('aarch64', PRODUCTION_20261113 + ['BERBERIS_FP_SPECIAL_FALLBACK=1',
                                               'LD_LIBRARY_PATH=/data/local/tmp/tg-fz']),
})
# Production switches since 2026-11-14 13:09 (library 78b6b2b1), pinned.
PRODUCTION_20261114 = PRODUCTION_20261113 + ['BERBERIS_FP_SPECIAL_FALLBACK=1',
                                             'BERBERIS_SPILL_SLOT_COALESCING=1',
                                             'BERBERIS_CALLEE_SAVED_GPRS=0']
_LOOP_FREQUENCY_SWITCHES = ['BERBERIS_LOOP_FREQUENCY_ALLOCATION', 'BERBERIS_GEORGE_COALESCING',
                            'BERBERIS_SINK_PURE_NODES']


def _loop_frequency_variant(enabled, callee_saved=False, library='tg-lf', switches=None):
    # Candidate library in /data/local/tmp/tg-lf (2026-11-14); every new
    # switch is pinned, on or off.
    names = switches or _LOOP_FREQUENCY_SWITCHES
    pinned = [f'{name}={int(name in enabled)}' for name in names]
    production = [f'BERBERIS_CALLEE_SAVED_GPRS={int(callee_saved)}'
                  if e.startswith('BERBERIS_CALLEE_SAVED_GPRS=') else e for e in PRODUCTION_20261114]
    return ('aarch64', production + pinned + [f'LD_LIBRARY_PATH=/data/local/tmp/{library}'])


# Second candidate (tg-lf4): adds berberis.eager_fp_environment.
_LF4_SWITCHES = _LOOP_FREQUENCY_SWITCHES + ['BERBERIS_EAGER_FP_ENVIRONMENT']


def _lf4_variant(enabled, callee_saved=False):
    return _loop_frequency_variant(enabled, callee_saved, library='tg-lf4', switches=_LF4_SWITCHES)


def _lf4_without(name):
    # All three allocation switches and the 21-GPR bank, minus one.
    return _lf4_variant([s for s in _LOOP_FREQUENCY_SWITCHES if not s.endswith(name)], True)


VARIANTS.update({
    'cur3': ('aarch64', PRODUCTION_20261114),
    'lfbase': _loop_frequency_variant([]),
    'lfsink': _loop_frequency_variant(['BERBERIS_SINK_PURE_NODES']),
    'lfall': _loop_frequency_variant(_LOOP_FREQUENCY_SWITCHES),
    'lfall21': _loop_frequency_variant(_LOOP_FREQUENCY_SWITCHES, callee_saved=True),
    'lf4base': _lf4_variant([]),
    'lf4eager': _lf4_variant(['BERBERIS_EAGER_FP_ENVIRONMENT']),
    'lf4r21': _lf4_variant(_LOOP_FREQUENCY_SWITCHES, True),
    'lf4r21e': _lf4_variant(_LF4_SWITCHES, True),
    'lf4nolf': _lf4_without('LOOP_FREQUENCY_ALLOCATION'),
    'lf4nog': _lf4_without('GEORGE_COALESCING'),
    'lf4nosink': _lf4_without('SINK_PURE_NODES'),
})
# Production switches since 2026-11-14 17:17 (library d5f0529f), pinned.
PRODUCTION_20261114B = [
    'BERBERIS_CALLEE_SAVED_GPRS=1' if e.startswith('BERBERIS_CALLEE_SAVED_GPRS=') else e
    for e in PRODUCTION_20261114] + [f'{name}=1' for name in _LF4_SWITCHES]
VARIANTS.update({
    'cur4': ('aarch64', PRODUCTION_20261114B),
    # Region-tails candidate in /data/local/tmp/tg-tails (2026-11-14 evening).
    'tlbase': ('aarch64', PRODUCTION_20261114B + ['BERBERIS_REGION_TAILS=0',
                                                  'LD_LIBRARY_PATH=/data/local/tmp/tg-tails']),
    'tltails': ('aarch64', PRODUCTION_20261114B + ['BERBERIS_REGION_TAILS=1',
                                                   'LD_LIBRARY_PATH=/data/local/tmp/tg-tails']),
    # Region tails plus bitwise-only FP regions without FCSR, in tg-tb.
    'tbbase': ('aarch64', PRODUCTION_20261114B + ['BERBERIS_REGION_TAILS=0',
                                                  'BERBERIS_BITWISE_FP_SKIP_FCSR=0',
                                                  'LD_LIBRARY_PATH=/data/local/tmp/tg-tb']),
    'tbbit': ('aarch64', PRODUCTION_20261114B + ['BERBERIS_REGION_TAILS=0',
                                                 'BERBERIS_BITWISE_FP_SKIP_FCSR=1',
                                                 'LD_LIBRARY_PATH=/data/local/tmp/tg-tb']),
    'tbboth': ('aarch64', PRODUCTION_20261114B + ['BERBERIS_REGION_TAILS=1',
                                                  'BERBERIS_BITWISE_FP_SKIP_FCSR=1',
                                                  'LD_LIBRARY_PATH=/data/local/tmp/tg-tb']),
    # Region tails limited to loop-free code (tg-tb2).
    't2base': ('aarch64', PRODUCTION_20261114B + ['BERBERIS_REGION_TAILS=0',
                                                  'BERBERIS_BITWISE_FP_SKIP_FCSR=0',
                                                  'LD_LIBRARY_PATH=/data/local/tmp/tg-tb2']),
    't2tails': ('aarch64', PRODUCTION_20261114B + ['BERBERIS_REGION_TAILS=1',
                                                   'BERBERIS_BITWISE_FP_SKIP_FCSR=0',
                                                   'LD_LIBRARY_PATH=/data/local/tmp/tg-tb2']),
    't2both': ('aarch64', PRODUCTION_20261114B + ['BERBERIS_REGION_TAILS=1',
                                                  'BERBERIS_BITWISE_FP_SKIP_FCSR=1',
                                                  'LD_LIBRARY_PATH=/data/local/tmp/tg-tb2']),
})
# Production switches since 2026-11-14 21:11 (library bb24004b), pinned.
PRODUCTION_20261114C = PRODUCTION_20261114B + ['BERBERIS_REGION_TAILS=1',
                                               'BERBERIS_BITWISE_FP_SKIP_FCSR=1']
VARIANTS.update({
    'cur5': ('aarch64', PRODUCTION_20261114C),
    # Chained FP mode candidate in /data/local/tmp/tg-chained.
    'cfbase': ('aarch64', PRODUCTION_20261114C + ['BERBERIS_CHAINED_FP_MODE=0',
                                                  'LD_LIBRARY_PATH=/data/local/tmp/tg-chained']),
    'cfon': ('aarch64', PRODUCTION_20261114C + ['BERBERIS_CHAINED_FP_MODE=1',
                                                'LD_LIBRARY_PATH=/data/local/tmp/tg-chained']),
})
# Production switches since 2026-11-14 23:52 (library aa8fff41), pinned.
PRODUCTION_20261114D = PRODUCTION_20261114C + ['BERBERIS_CHAINED_FP_MODE=1']
VARIANTS.update({
    'cur6': ('aarch64', PRODUCTION_20261114D),
    # Deferred FPSR Flag folding candidate in /data/local/tmp/tg-defer
    # (2026-11-15), switch pinned off and on.
    'dfbase': ('aarch64', PRODUCTION_20261114D + ['BERBERIS_DEFERRED_FPSR_FLAGS=0',
                                                  'LD_LIBRARY_PATH=/data/local/tmp/tg-defer']),
    'dfon': ('aarch64', PRODUCTION_20261114D + ['BERBERIS_DEFERRED_FPSR_FLAGS=1',
                                                'LD_LIBRARY_PATH=/data/local/tmp/tg-defer']),
    # Call inlining candidate in /data/local/tmp/tg-inline (2026-11-15), on
    # top of deferred FPSR Flags, switch pinned off and on.
    'il0': ('aarch64', PRODUCTION_20261114D + ['BERBERIS_DEFERRED_FPSR_FLAGS=0',
                                               'BERBERIS_CALL_INLINING=0',
                                               'LD_LIBRARY_PATH=/data/local/tmp/tg-inline']),
    'ilbase': ('aarch64', PRODUCTION_20261114D + ['BERBERIS_DEFERRED_FPSR_FLAGS=1',
                                                  'BERBERIS_CALL_INLINING=0',
                                                  'LD_LIBRARY_PATH=/data/local/tmp/tg-inline']),
    'ilon': ('aarch64', PRODUCTION_20261114D + ['BERBERIS_DEFERRED_FPSR_FLAGS=1',
                                                'BERBERIS_CALL_INLINING=1',
                                                'LD_LIBRARY_PATH=/data/local/tmp/tg-inline']),
})
# Production switches since 2026-11-15 13:51 (library 40c00141), pinned.
PRODUCTION_20261115 = PRODUCTION_20261114D + ['BERBERIS_DEFERRED_FPSR_FLAGS=1']
VARIANTS.update({
    'cur7': ('aarch64', PRODUCTION_20261115),
    # Native FZ candidate in /data/local/tmp/tg-fz (2026-11-15), switch pinned
    # off and on; the kernels run with FZ clear.
    'fz0': ('aarch64', PRODUCTION_20261115 + ['BERBERIS_NATIVE_FZ=0',
                                              'LD_LIBRARY_PATH=/data/local/tmp/tg-fz']),
    'fz1': ('aarch64', PRODUCTION_20261115 + ['BERBERIS_NATIVE_FZ=1',
                                              'LD_LIBRARY_PATH=/data/local/tmp/tg-fz']),
})
# Production switches since 2026-11-17 23:01 (library 23986649): native FZ
# (2026-11-15 16:13) and native FRECPS/FRSQRTS. fz_ignore, fast_nan and
# fast_estimate are on by default; the kernels run with FZ and DN clear.
PRODUCTION_20261117 = PRODUCTION_20261115 + ['BERBERIS_NATIVE_FZ=1', 'BERBERIS_NATIVE_FP_STEP=1']
_CONVERT_SWITCHES = ['BERBERIS_NATIVE_FP_ROUND', 'BERBERIS_NATIVE_FP_FIXED',
                     'BERBERIS_NATIVE_UCVTF64', 'BERBERIS_NATIVE_FP_VCONVERT']
VARIANTS.update({
    'cur8': ('aarch64', PRODUCTION_20261117),
    # Second-tier P0 candidate in /data/local/tmp/tg-p0 (2026-11-18): Berberis
    # a0b36c40 plus diagnostics-only statistics; conversion switches off/on.
    'p0': ('aarch64', PRODUCTION_20261117 + [f'{name}=0' for name in _CONVERT_SWITCHES] +
           ['LD_LIBRARY_PATH=/data/local/tmp/tg-p0']),
    'p0conv': ('aarch64', PRODUCTION_20261117 + [f'{name}=1' for name in _CONVERT_SWITCHES] +
               ['LD_LIBRARY_PATH=/data/local/tmp/tg-p0']),
    # Same as p0 with runtime diagnostics, for compile statistics only (the
    # perf map and log writes make its timings unrepresentative).
    'p0prof': ('aarch64', PRODUCTION_20261117 + [f'{name}=0' for name in _CONVERT_SWITCHES] +
               ['BERBERIS_PROFILING=1', 'LD_LIBRARY_PATH=/data/local/tmp/tg-p0']),
})
# P0.5 candidate in /data/local/tmp/tg-p05 (2026-11-18): wide hot regions off
# and on, with the conversion switches on as they would be deployed; the prof
# variants add diagnostics for compile statistics only.
_P05 = PRODUCTION_20261117 + [f'{name}=1' for name in _CONVERT_SWITCHES]
VARIANTS.update({
    'w0': ('aarch64', _P05 + ['BERBERIS_WIDE_HOT_REGIONS=0',
                              'LD_LIBRARY_PATH=/data/local/tmp/tg-p05']),
    'w1': ('aarch64', _P05 + ['BERBERIS_WIDE_HOT_REGIONS=1',
                              'LD_LIBRARY_PATH=/data/local/tmp/tg-p05']),
    'w0prof': ('aarch64', _P05 + ['BERBERIS_WIDE_HOT_REGIONS=0', 'BERBERIS_PROFILING=1',
                                  'LD_LIBRARY_PATH=/data/local/tmp/tg-p05']),
    'w1prof': ('aarch64', _P05 + ['BERBERIS_WIDE_HOT_REGIONS=1', 'BERBERIS_PROFILING=1',
                                  'LD_LIBRARY_PATH=/data/local/tmp/tg-p05']),
})
# Background gear-up candidate in /data/local/tmp/tg-bg (2026-11-20): the
# production switches with gear-up compiled on the executing thread (bg0) or
# by one background worker (bg1). Run with --cpu-mask 5 (cpu0 and cpu2, two
# cores) so that the worker does not share the core of the guest thread.
_BG = _P05 + ['BERBERIS_WIDE_HOT_REGIONS=0', 'LD_LIBRARY_PATH=/data/local/tmp/tg-bg']
VARIANTS.update({
    'bg0': ('aarch64', _BG + ['BERBERIS_BACKGROUND_GEAR_UP=0']),
    'bg1': ('aarch64', _BG + ['BERBERIS_BACKGROUND_GEAR_UP=1']),
    'bg1prof': ('aarch64', _BG + ['BERBERIS_BACKGROUND_GEAR_UP=1', 'BERBERIS_PROFILING=1']),
})
# Data-driven recovery candidate in /data/local/tmp/tg-dr (2026-11-21): the
# production switches (background gear-up persisted since 2026-11-20) with
# cold recovery stubs (dr0) or recovery tables (dr1). Run with --cpu-mask 5.
_DR = _P05 + ['BERBERIS_WIDE_HOT_REGIONS=0', 'BERBERIS_BACKGROUND_GEAR_UP=1',
              'LD_LIBRARY_PATH=/data/local/tmp/tg-dr']
VARIANTS.update({
    'dr0': ('aarch64', _DR + ['BERBERIS_DATA_RECOVERY=0']),
    'dr1': ('aarch64', _DR + ['BERBERIS_DATA_RECOVERY=1']),
})
# Second-tier P1.4 acceptance (2026-11-21): the same code generation as JIT
# hot regions (fj, gear-up on the executing thread's worker) and as version 2
# function units from a test AOT broker (fa; tests/p14-20261121/p14-broker.py
# starts it, run with --remote-directory where it compiled the binaries). AOT
# code is not tiered up, so fa measures function units in steady state.
_P14 = _DR + ['BERBERIS_DATA_RECOVERY=1', 'BERBERIS_AOT_FUNCTION_UNITS=1']
VARIANTS.update({
    'fj': ('aarch64', _P14 + ['BERBERIS_AOT_SYSTEM_SOCKET=/data/local/tmp/p14-aot/none']),
    'fa': ('aarch64', _P14 + ['BERBERIS_AOT_SYSTEM_SOCKET=/data/local/tmp/p14-aot/sock']),
})
PERF_EVENTS = 'instructions,cycles,branch-misses'
# Development screening set: FP-bound, memory-bound, call-heavy and integer
# kernels, one round (~5 min for two translated variants). Use the full set
# and three rounds before drawing conclusions or committing.
QUICK_CASES = ['montecarlo', 'fft', 'lu', 'sparse', 'Reductions-flt',
               'IndirectAddressing-flt', 'bullet-ragdolls', 'lzma']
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
    parser.add_argument('--cases', nargs='+', choices=CASES, default=None)
    parser.add_argument('--quick', action='store_true',
                        help='screening run: QUICK_CASES and one round unless overridden')
    parser.add_argument('--cpu-mask', default='1')
    parser.add_argument('--root-host', default='la64-root')
    parser.add_argument('--timeout', type=int, default=240)
    parser.add_argument('--variants', nargs='+', default=None)
    parser.add_argument('--extra-variants', type=Path,
                        help='JSON object of further variants, name -> [architecture, '
                             '[environment...]], e.g. one per test AOT broker')
    parser.add_argument('--max-region-insns', type=int,
                        help='override BERBERIS_MAX_REGION_INSNS (default: runtime default)')
    parser.add_argument('--remote-directory',
                        help='stage into (or reuse) this container directory instead of a new '
                             'one, e.g. where a test AOT broker compiled the binaries; it is '
                             'kept afterwards')
    parser.add_argument('--perf-stat', action='store_true',
                        help='count host instructions/cycles for each process tree')
    args = parser.parse_args()
    if args.extra_variants:
        VARIANTS.update({name: (arch, env) for name, (arch, env) in
                         json.loads(args.extra_variants.read_text()).items()})
    if args.variants is None:
        args.variants = list(VARIANTS)
    unknown = [v for v in args.variants if v not in VARIANTS]
    if unknown:
        parser.error('unknown variants: ' + ' '.join(unknown))
    if args.cases is None:
        args.cases = list(QUICK_CASES) if args.quick else list(CASES)
    if args.quick and '--rounds' not in ' '.join(__import__('sys').argv):
        args.rounds = 1
    if args.variants[0] != 'native':
        parser.error('the native reference variant must be listed first')
    env = ENV + ([f'BERBERIS_MAX_REGION_INSNS={args.max_region_insns}']
                 if args.max_region_insns else [])
    if args.rounds < 1 or args.timeout < 10 or not re.fullmatch(r'[0-9a-fA-F]+', args.cpu_mask):
        parser.error('positive rounds, timeout >= 10 and hexadecimal CPU mask required')
    args.output.mkdir(parents=True, exist_ok=False)
    build = json.loads((args.build / 'build.json').read_text())
    # One multiplexed connection: every command reuses it instead of a fresh
    # handshake. On 2026-11-14 fresh handshakes occasionally outlasted an 8 s
    # ConnectTimeout ("Connection reset ... [preauth]") and aborted whole runs.
    ssh = ['ssh', '-o', 'ConnectTimeout=20', '-o', 'ControlMaster=auto',
           '-o', 'ControlPath=/tmp/ntb-cm-%C', '-o', 'ControlPersist=120']

    def remote(cmd, timeout=30, **kwargs):
        return subprocess.run([*ssh, args.root_host, shlex.join(map(str, cmd))],
                              timeout=timeout, check=True, **kwargs)
    def read(cmd):
        return remote(cmd, text=True, capture_output=True).stdout.strip()
    if read(['lxc-info', '-P', '/var/lib/waydroid/lxc', '-n', 'waydroid', '-sH']) != 'RUNNING':
        raise RuntimeError('Waydroid must be running')
    boot = read(['cat', '/proc/sys/kernel/random/boot_id'])
    directory = args.remote_directory or '/data/local/tmp/native-translation-bench-' + str(
        time.time_ns())
    archive = args.output / 'executables.tar'
    with tarfile.open(archive, 'w') as tar:
        for name, digest in build['binaries'].items():
            arch, binary = name.split('/')
            path = args.build / arch / 'bin' / binary
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
                raise RuntimeError('binary changed since build: ' + str(path))
            tar.add(path, arcname=name, recursive=False)
    # Staging is idempotent (fresh directory, full archive), so an ssh failure
    # (exit 255) is retried; the staged hashes are verified below either way.
    # A reused directory that already holds these binaries is not rewritten:
    # their file identity is what a test AOT broker compiled.
    staged = False
    if args.remote_directory:
        check = subprocess.run([*ssh, args.root_host, shlex.join(
            [*LXC, '/system/bin/sha256sum', *[directory + '/' + name for name in build['binaries']]])],
            text=True, capture_output=True, timeout=60)
        present = dict(reversed(line.split(maxsplit=1)) for line in check.stdout.splitlines())
        staged = check.returncode == 0 and all(
            present.get(directory + '/' + name) == digest for name, digest in build['binaries'].items())
    for attempt in range(0 if staged else 3):
        try:
            with archive.open('rb') as stream:
                remote([*LXC, '/system/bin/sh', '-c', 'mkdir -p ' + shlex.quote(directory) +
                        ' && tar -xf - -C ' + shlex.quote(directory)], stdin=stream)
            break
        except subprocess.CalledProcessError as failure:
            if failure.returncode != 255 or attempt == 2:
                raise
            time.sleep(5)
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
                'env': env, 'variants': {v: VARIANTS[v] for v in args.variants},
                'perf_stat': PERF_EVENTS if args.perf_stat else None, 'rounds': args.rounds,
                'quick': args.quick, 'cases': {k: CASES[k] for k in args.cases},
                'started_at': time.strftime('%Y-%m-%dT%H:%M:%S%z')}
    (args.output / 'metadata.json').write_text(json.dumps(metadata, indent=2) + '\n')
    all_rows, references, errors = [], {}, []
    if args.perf_stat:
        remote(['mkdir', '-p', '/root/native-translation-bench-perf'])
    for round_index in range(args.rounds):
        for name in args.cases:
            # Rotate variant order each round; the first round always starts
            # with native so that the reference output exists.
            shift = round_index % len(args.variants)
            for variant in args.variants[shift:] + args.variants[:shift]:
                arch, extra_env = VARIANTS[variant]
                # Prevent ordinary screen-idle freezing without changing timeout settings.
                # Waydroid freezes the whole container on screen-off. The wakeup is a
                # helper: a transient ssh/lxc-attach failure (seen 2026-11-14) is
                # retried and must not abort the run; the workload's own command
                # still fails loudly.
                for attempt in range(3):
                    try:
                        read([*LXC, '/system/bin/input', 'keyevent', 'KEYCODE_WAKEUP'])
                        break
                    except subprocess.CalledProcessError:
                        time.sleep(2)
                binary, *params = CASES[name]
                stem = f'{name}-{variant}-{round_index}'
                command = ['timeout', '-k', '5', str(args.timeout)]
                if args.perf_stat:
                    command += ['perf', 'stat', '-x', ',', '-e', PERF_EVENTS,
                                '-o', f'/root/native-translation-bench-perf/{stem}.csv', '--']
                command += [*LXC, '/system/bin/taskset', args.cpu_mask,
                            '/system/bin/env', *env, *extra_env]
                if arch == 'aarch64':
                    command += ['/system/bin/berberis_program_runner_arm64']
                command += [directory + '/' + arch + '/' + binary, *params]
                (args.output / (stem + '.command.json')).write_text(json.dumps(command) + '\n')
                print(f'round {round_index + 1}: {name} {variant}', flush=True)
                with (args.output / (stem + '.stdout')).open('w') as out, (args.output / (stem + '.stderr')).open('w') as err:
                    try:
                        # ssh exits 255 only for its own failures (a dropped
                        # connection, seen 2026-11-14 even when multiplexed);
                        # the workload is rerun from scratch, never resumed.
                        for attempt in range(3):
                            out.seek(0)
                            out.truncate()
                            err.seek(0)
                            err.truncate()
                            try:
                                remote(command, timeout=args.timeout + 15, stdout=out, stderr=err)
                                break
                            except subprocess.CalledProcessError as failure:
                                if failure.returncode != 255 or attempt == 2:
                                    raise
                                print(f'  ssh failure, retrying ({attempt + 1})', flush=True)
                                time.sleep(5)
                        out.flush()
                        rows = parse((args.output / (stem + '.stdout')).read_text())
                        if name not in references:
                            if variant != 'native':
                                raise ValueError('missing native reference')
                            references[name] = rows[0]['output']
                        for row in rows:
                            compare(references[name], row['output'], name)
                            row.update(case=name, arch=arch, variant=variant, round=round_index)
                        if args.perf_stat:
                            csv = read(['cat', f'/root/native-translation-bench-perf/{stem}.csv'])
                            (args.output / (stem + '.perf.csv')).write_text(csv + '\n')
                            counters = {}
                            for line in csv.splitlines():
                                fields = line.split(',')
                                if len(fields) > 2 and fields[0].isdigit():
                                    counters[fields[2]] = int(fields[0])
                            for row in rows:
                                row['process_counters'] = counters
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
        for arch in args.variants:
            rows = [r for r in all_rows if r['case'] == name and r['variant'] == arch]
            if len(rows) != args.rounds * 3:
                continue
            warm = [r['seconds'] for r in rows if r['iteration'] > 0]
            values[arch] = {'first_seconds': statistics.median(r['seconds'] for r in rows if r['iteration'] == 0),
                            'warm_seconds': statistics.median(warm), 'min_warm': min(warm), 'max_warm': max(warm)}
            if args.perf_stat:
                # Whole-process counts, once per process (iteration 0 row).
                for key in ['instructions', 'cycles', 'branch-misses']:
                    counts = [r['process_counters'].get(key) for r in rows if r['iteration'] == 0]
                    if all(counts):
                        values[arch][key] = statistics.median(counts)
            if name == 'lzma':
                for key in ['encode_seconds', 'decode_seconds']:
                    values[arch][key] = statistics.median(r[key] for r in rows if r['iteration'] > 0)
        if 'native' in values:
            base = values['native']
            for variant in args.variants[1:]:
                if variant in values:
                    values[variant]['slowdown'] = values[variant]['warm_seconds'] / base['warm_seconds']
                    if 'instructions' in values[variant] and 'instructions' in base:
                        values[variant]['instruction_ratio'] = (
                            values[variant]['instructions'] / base['instructions'])
        summary[name] = values
    (args.output / 'summary.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(json.dumps(summary, indent=2), flush=True)
    return bool(errors)


if __name__ == '__main__':
    raise SystemExit(main())
