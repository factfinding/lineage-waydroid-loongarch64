#!/usr/bin/env python3
"""Classify `perf script -F tid,time,ip,dso,dsoff,sym` samples of one
translated process (device side, streaming) into a compact TSV:

    time  tid  category  key

category:
  aot     key = artifact-tag:unit-index:host-offset-in-unit
  jit     key = guest-start(hex):host-offset-in-region:name-prefix  (perf map)
  bb      key = libberberis_arm64.so file offset (hex), resolved later
  kernel  key = symbol
  lib     key = dso-basename:symbol
  other   key = dso

Also writes units-<tag>.tsv (index, vaddr, guest_size, chunk file offset +
code offset, code size) for every artifact that received samples.
"""
import bisect
import gzip
import os
import struct
import sys

script, perf_map, out_dir = sys.argv[1], sys.argv[2], sys.argv[3]

HEADER = struct.Struct('<8Q32s32s32s')
CHUNK = struct.Struct('<4Q')
UNIT = struct.Struct('<6Q8I32s')


class Artifact:
    def __init__(self, path, tag):
        self.path, self.tag = path, tag
        with open(path, 'rb') as f:
            h = HEADER.unpack(f.read(HEADER.size))
            magic, file_bytes, index_offset, units, chunks_offset, chunks = h[:6]
            assert magic == 0x31544f413436414c, path
            f.seek(chunks_offset)
            self.chunks = [CHUNK.unpack(f.read(CHUNK.size)) for _ in range(chunks)]
            f.seek(index_offset)
            raw = f.read(UNIT.size * units)
        self.units = []
        for i in range(units):
            u = UNIT.unpack_from(raw, i * UNIT.size)
            file_offset, vaddr, source_offset, refs_offset, recovery_offset, chunk = u[:6]
            source_size, guest_size, code_offset, code_size = u[6:10]
            start = self.chunks[chunk][0] + code_offset
            self.units.append((start, code_size, vaddr, guest_size))
        self.units.sort()
        self.starts = [u[0] for u in self.units]

    def find(self, off):
        i = bisect.bisect_right(self.starts, off) - 1
        if i >= 0 and off < self.units[i][0] + self.units[i][1]:
            return i, off - self.units[i][0]
        return None

    def dump(self, out):
        with open(out, 'w') as f:
            for i, (start, size, vaddr, gsize) in enumerate(self.units):
                f.write(f'{i}\t{vaddr:x}\t{gsize}\t{start:x}\t{size}\n')


jit = []
with open(perf_map) as f:
    for line in f:
        p = line.split()
        if len(p) == 3:
            jit.append((int(p[0], 16), int(p[1], 16), p[2]))
jit.sort()
jit_starts = [j[0] for j in jit]

artifacts = {}
counts = {}
out = gzip.open(os.path.join(out_dir, 'samples.tsv.gz'), 'wt')
with open(script, errors='replace') as f:
    for line in f:
        # tid time: ip sym+off (dso+0xoff)   -- sym may contain spaces
        line = line.rstrip('\n')
        try:
            head, rest = line.split(':', 1)
            tid, t = head.split()
            rest = rest.strip()
            ip_s, rest = rest.split(None, 1)
            ip = int(ip_s, 16)
            lp = rest.rfind('(')
            sym = rest[:lp].strip()
            dso_part = rest[lp + 1:-1]
            if '+0x' in dso_part:
                dso, dsoff = dso_part.rsplit('+0x', 1)
                dsoff = int(dsoff, 16)
            else:
                dso, dsoff = dso_part, None
        except ValueError:
            continue
        if dso.endswith('.aot') and dsoff is not None:
            a = artifacts.get(dso)
            if a is None:
                host = '/home/noctis/.local/share/waydroid/data' + dso[len('/data'):]
                a = artifacts[dso] = Artifact(host, f'a{len(artifacts)}')
            r = a.find(dsoff)
            cat, key = ('aot', f'{a.tag}:{r[0]}:{r[1]}') if r else ('aot', f'{a.tag}:?:{dsoff:x}')
        elif 'libberberis_arm64.so' in dso and dsoff is not None:
            cat, key = 'bb', f'{dsoff:x}'
        elif dso.startswith('[kernel'):
            cat, key = 'kernel', sym.split('+')[0] or '?'
        else:
            i = bisect.bisect_right(jit_starts, ip) - 1
            if i >= 0 and ip < jit[i][0] + jit[i][1]:
                name = jit[i][2]
                g = name.rsplit('_0x', 1)
                gs = g[1].split('+')[0] if len(g) == 2 else '?'
                cat, key = 'jit', f'{gs}:{ip - jit[i][0]:x}:{g[0][-24:]}'
            elif dso in ('[unknown]', '//anon') or dso.startswith('[anon'):
                cat, key = 'other', 'anon'
            else:
                cat, key = 'lib', os.path.basename(dso) + ':' + (sym.split('+')[0] or '?')
        out.write(f'{t}\t{tid}\t{cat}\t{key}\n')
        counts[cat] = counts.get(cat, 0) + 1
out.close()
with open(os.path.join(out_dir, 'artifacts.tsv'), 'w') as f:
    for dso, a in artifacts.items():
        f.write(f'{a.tag}\t{dso}\n')
        a.dump(os.path.join(out_dir, f'units-{a.tag}.tsv'))
print(counts)
