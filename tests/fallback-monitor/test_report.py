#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
import importlib.util
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[2] / 'scripts/berberis-fallback-monitor.py'
spec = importlib.util.spec_from_file_location('monitor', SCRIPT)
monitor = importlib.util.module_from_spec(spec)
spec.loader.exec_module(monitor)


class ReportTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)

    def tearDown(self):
        self.temp.cleanup()

    def profile(self, name, counts=4, build=b'abc', key=0xd503201f + 1):
        data = bytearray(monitor.HEADER.pack(b'BFBMON1\0', 1, monitor.CAPACITY,
                         12, 10001, 900, 3, b'test.app', build, b''))
        data += monitor.RECORD.pack(key, counts, 1, 2, 1, 0, 0x1234, 0x5678)
        data += bytes(monitor.RECORD.size * (monitor.CAPACITY - 1))
        path = self.root / name
        path.write_bytes(data)
        return path

    def test_raw_words_and_metadata(self):
        info, rows = monitor.read_profile(self.profile('a'))
        self.assertEqual(info['app'], 'test.app')
        self.assertEqual(info['build_id'], 'abc')
        self.assertEqual(rows[0xd503201f]['cached_entries'], 2)
        self.assertEqual(rows[0xd503201f]['example_pc'], 0x1234)

    def test_partial_header_and_bad_key_rejected(self):
        path = self.profile('a')
        path.write_bytes(path.read_bytes()[:-1])
        with self.assertRaises(ValueError):
            monitor.read_profile(path)
        with self.assertRaises(ValueError):
            monitor.read_profile(self.profile('bad', key=(1 << 32) + 1))

    def test_unpublished_slots_not_read(self):
        _, rows = monitor.read_profile(self.profile('a', key=(1 << 63) | 42))
        self.assertEqual(rows, {})

    def test_duplicate_exports_not_double_counted_and_builds_separate(self):
        first = self.profile('first', 4)
        later = self.profile('later', 10)
        other_build = self.profile('new-build', 20, build=b'def')
        with patch.object(monitor, 'disassemble', return_value=({}, 'test')):
            result = monitor.summarize([first, later, other_build], self.root / 'out')
        self.assertEqual(len(result['processes']), 2)
        self.assertEqual(result['dropped'], 6)
        rows = {row['build_id']: row for row in result['instructions']}
        self.assertEqual(rows['abc']['interpreted'], 10)
        self.assertEqual(rows['def']['interpreted'], 20)
        self.assertTrue((self.root / 'out/instructions.csv').is_file())

    def test_v2_separates_skipped_events_and_merges_live_snapshots(self):
        paths = []
        for i, skipped in enumerate((7, 11)):
            data = monitor.HEADER_V2.pack(b'BFBMON2\0', 2, 65536, 19, 10001,
                12345, 5, b'test.app', b'new', 1, skipped, b'')
            data += monitor.RECORD.pack(0x1e674001 + 1, 10 + i, 1, 10, 0, 0, 4, 8)
            data += bytes(monitor.RECORD.size * 65535)
            path = self.root / str(i)
            path.write_bytes(data)
            paths.append(path)
        with patch.object(monitor, 'disassemble', return_value=({}, 'test')):
            report = monitor.summarize(paths, self.root / 'v2')
        self.assertEqual(report['dropped'], 5)
        self.assertEqual(report['skipped'], 11)
        self.assertEqual(report['instructions'][0]['interpreted'], 11)
        self.assertEqual(report['processes'][0]['version'], 2)
        paths[0].write_bytes(paths[0].read_bytes()[:300])
        with self.assertRaises(ValueError):
            monitor.read_profile(paths[0])

    def test_llvm_decodes_original_words_without_masking_variants(self):
        words = [0x0ea12842, 0x1e03c142, 0x0c408800, 0xffffffff]
        decoded, version = monitor.disassemble(words)
        if 'unavailable' in version:
            self.skipTest(version)
        self.assertTrue(decoded[words[0]].startswith('xtn'))
        self.assertTrue(decoded[words[1]].startswith('ucvtf'))
        self.assertTrue(decoded[words[2]].startswith('ld2'))
        self.assertIn('unknown', decoded[words[3]])


if __name__ == '__main__':
    unittest.main()
