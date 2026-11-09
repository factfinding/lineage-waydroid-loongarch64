#!/usr/bin/env python3
"""Materialize libunwindstack's fixture links before running device tests.

Run on the host, passing the staged offline_files directory through /proc/PID/root.
The Android test's best-effort std::filesystem link creation may silently fail.
"""
import argparse
from pathlib import Path
import os

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('directory', type=Path)
args = parser.parse_args()
count = 0
for manifest in args.directory.rglob('links.txt'):
    for line in manifest.read_text().splitlines():
        if not line.strip():
            continue
        target, name = line.split()
        destination = manifest.parent / name
        if not destination.exists():
            os.symlink(target, destination)
            count += 1
            print(destination, '->', target)
print('Created fixture links:', count)
