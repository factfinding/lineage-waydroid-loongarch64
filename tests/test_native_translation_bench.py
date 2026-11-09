#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Keep malformed or incorrect workload output out of performance reports."""
import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / 'scripts/run-native-translation-bench.py'
spec = importlib.util.spec_from_file_location('native_translation_bench', path)
bench = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench)


class ResultValidationTest(unittest.TestCase):
    def fixture(self):
        return ''.join(f'BENCH_BEGIN {i}\nCHECK lzma 100810 1951200437\n'
                       f'LZMA_TIME 0.1 0.02\nBENCH_END {i} 0.13 0\n' for i in range(3))

    def test_complete_codec_results(self):
        rows = bench.parse(self.fixture())
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1]['encode_seconds'], .1)
        bench.compare(rows[0]['output'], rows[1]['output'], 'lzma')

    def test_truncated_crashed_and_reordered_output(self):
        text = self.fixture()
        for broken in [text[:text.rfind('BENCH_END')], text.replace('0.13 0', '0.13 4', 1),
                       text.replace('BENCH_BEGIN 1', 'BENCH_BEGIN 2', 1),
                       text.replace('0.13 0', '0.00 0', 1)]:
            with self.subTest(broken=broken), self.assertRaises(ValueError):
                bench.parse(broken)

    def test_checksum_and_nonfinite_rejected(self):
        for expected, actual, name in [('CHECK lzma 123 999', 'CHECK lzma 123 998', 'lzma'),
                                       ('CHECK lu 1.0', 'CHECK lu 1.01', 'lu'),
                                       ('CHECK lu nan', 'CHECK lu nan', 'lu'),
                                       ('CHECK lu inf', 'CHECK lu inf', 'lu')]:
            with self.subTest(name=name), self.assertRaises(ValueError):
                bench.compare(expected, actual, name)

    def test_float_rounding_tolerance(self):
        bench.compare('s311 0.00 1.00000000', 's311 0.00 1.00000001', 'Reductions-flt')
        with self.assertRaises(ValueError):
            bench.compare('s311 0.00 1.00000000', 's311 0.00 1.00000001', 'Reductions-dbl')


if __name__ == '__main__':
    unittest.main()
