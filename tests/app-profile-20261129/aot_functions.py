#!/usr/bin/env python3
"""Maps the AOT samples of app-profile-stop.sh output back to the guest
functions they execute: artifact file offset -> chunk -> unit -> guest vaddr
(the unit's first instruction, refined by its entry table) -> the function
that contains it (.eh_frame_hdr) -> a symbol when the library has one.

Usage: aot_functions.py SCRIPT BIN_DIR KEY=LIB [KEY=LIB...] [--top N] [--threads T1,T2]
  SCRIPT   PREFIX.script of app-profile-stop.sh
  BIN_DIR  holds KEY.index (the artifact's 160-byte header followed by the
           artifact from its index_offset on) and the guest libraries
  KEY      the first 12 hex digits of the artifact name, LIB the library file
"""
import bisect
import collections
import re
import struct
import subprocess
import sys

HZ = 499
LINE = re.compile(r"^\s*(.+?)\s+(\d+)\s+([\d.]+):\s+([0-9a-f]+)\s+(.*?)\s+\((.*)\)\s*$")


class Artifact:
    def __init__(self, path):
        self.data = data = open(path, "rb").read()
        (magic, file_bytes, index_offset, units, chunks_offset, chunks, source_bytes,
         entries) = struct.unpack_from("<8Q", data, 0)
        # A whole artifact, or its header followed by the artifact from
        # index_offset on (index_offset then maps to byte 160 of the file).
        self.complete = len(data) == file_bytes
        base = 0 if self.complete else 160 - index_offset
        self.chunks = [struct.unpack_from("<4Q", data, base + chunks_offset + 32 * i)
                       for i in range(chunks)]
        self.by_chunk = collections.defaultdict(list)
        self.units = []
        for i in range(units):
            (file_offset, vaddr, source_offset, refs_offset, recovery_offset, chunk,
             source_size, guest_size, code_offset, code_size) = struct.unpack_from(
                 "<6Q4I", data, base + index_offset + 112 * i)
            self.units.append((vaddr, file_offset, code_offset, code_size))
            self.by_chunk[chunk].append((code_offset, code_size, i))
        for v in self.by_chunk.values():
            v.sort()
        self.starts = {c: [x[0] for x in v] for c, v in self.by_chunk.items()}
        # Entries per unit, by host offset: (host_offset, source file offset).
        self.entries = collections.defaultdict(list)
        entry_base = base + chunks_offset + 32 * chunks
        for i in range(entries):
            file_offset, unit, host_offset = struct.unpack_from("<QII", data, entry_base + 16 * i)
            self.entries[unit].append((host_offset, file_offset))
        for v in self.entries.values():
            v.sort()
        self.chunk_starts = sorted((c[0], c[1], i) for i, c in enumerate(self.chunks))

    def guest(self, dsoff):
        """Returns (unit vaddr, approximate guest vaddr) or None."""
        i = bisect.bisect_right(self.chunk_starts, (dsoff, 1 << 64)) - 1
        if i < 0:
            return None
        start, size, chunk = self.chunk_starts[i]
        if dsoff >= start + size:
            return None
        off = dsoff - start
        lst = self.by_chunk[chunk]
        j = bisect.bisect_right(self.starts[chunk], off) - 1
        if j < 0:
            return None
        code_offset, code_size, u = lst[j]
        if off >= code_offset + code_size:
            return None
        vaddr, file_offset, _, _ = self.units[u]
        host = off - code_offset
        ent = self.entries.get(u)
        guest = vaddr
        if ent:
            k = bisect.bisect_right(ent, (host, 1 << 64)) - 1
            if k >= 0:
                guest = vaddr + (ent[k][1] - file_offset)
        return vaddr, guest


class Elf:
    def __init__(self, path):
        self.data = data = open(path, "rb").read()
        e_shoff, = struct.unpack_from("<Q", data, 0x28)
        e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", data, 0x3a)
        secs = [struct.unpack_from("<IIQQQQIIQQ", data, e_shoff + i * e_shentsize)
                for i in range(e_shnum)]
        shstr = secs[e_shstrndx]
        name = lambda s: data[shstr[4] + s[0]:data.index(b"\0", shstr[4] + s[0])].decode()
        self.sections = {name(s): s for s in secs}
        self.functions = self._eh_frame_hdr()
        self.symbols = self._symbols(path)

    def _eh_frame_hdr(self):
        s = self.sections.get(".eh_frame_hdr")
        if not s:
            return []
        addr, off = s[3], s[4]
        version, ptr_enc, count_enc, table_enc = self.data[off:off + 4]
        assert table_enc == 0x3b, "table encoding %#x" % table_enc  # datarel sdata4
        p = off + 4
        p += 4 if (ptr_enc & 0x0f) in (0x03, 0x0b) else 8
        count, = struct.unpack_from("<i" if (count_enc & 0x0f) == 0x0b else "<I", self.data, p)
        p += 4
        starts = []
        for i in range(count):
            loc, fde = struct.unpack_from("<ii", self.data, p + 8 * i)
            # FDE: length, CIE pointer, pc_begin (pcrel sdata4), pc_range (sdata4).
            fde_off = off + fde  # .eh_frame_hdr and .eh_frame share one load bias.
            pc_range, = struct.unpack_from("<I", self.data, fde_off + 12)
            starts.append((addr + loc, addr + loc + pc_range))
        return sorted(starts)

    def _symbols(self, path):
        syms = []
        for flag in ("-D", ""):
            try:
                out = subprocess.run(["nm", "-S", "--defined-only"] + ([flag] if flag else []) + [path],
                                     capture_output=True, text=True).stdout
            except OSError:
                continue
            for line in out.splitlines():
                parts = line.split()
                if len(parts) == 4 and parts[2] in "tTwW":
                    syms.append((int(parts[0], 16), int(parts[1], 16), parts[3]))
                elif len(parts) == 3 and parts[1] in "tTwW":  # No size (assembly).
                    syms.append((int(parts[0], 16), 0, parts[2]))
        syms = sorted(set(syms))
        return syms

    def function(self, vaddr, unit):
        """The FDE that covers vaddr; else the nearest symbol at or after the
        unit start (code without unwind information, such as hand-written
        assembly); else the unit start."""
        i = bisect.bisect_right(self.functions, (vaddr, 1 << 64)) - 1
        if i >= 0 and self.functions[i][0] <= vaddr < self.functions[i][1]:
            return self.functions[i][0]
        j = bisect.bisect_right(self.symbols, (vaddr, 1 << 64, "")) - 1
        if j >= 0 and self.symbols[j][0] >= unit:
            return self.symbols[j][0]
        return unit

    def symbol(self, vaddr):
        i = bisect.bisect_right(self.symbols, (vaddr, 1 << 64, "")) - 1
        while i >= 0:
            start, size, name = self.symbols[i]
            # A sized symbol must cover vaddr; an unsized one only names the
            # function that starts there.
            if start <= vaddr < start + max(size, 1):
                return name
            if vaddr - start > 1 << 20:
                break
            i -= 1
        return None


def main():
    args = sys.argv[1:]
    top = 25
    threads_filter = None
    if "--top" in args:
        i = args.index("--top")
        top = int(args[i + 1])
        del args[i:i + 2]
    if "--threads" in args:
        i = args.index("--threads")
        threads_filter = set(args[i + 1].split(","))
        del args[i:i + 2]
    script, bindir = args[0], args[1]
    libs = dict(a.split("=", 1) for a in args[2:])
    arts = {k: Artifact("%s/%s.index" % (bindir, k)) for k in libs}
    elfs = {k: Elf("%s/%s" % (bindir, v)) for k, v in libs.items()}
    total = 0
    unmapped = collections.Counter()
    per_lib = collections.Counter()
    per_func = collections.defaultdict(collections.Counter)  # key -> function -> samples
    per_func_thread = collections.defaultdict(collections.Counter)
    for line in open(script, errors="replace"):
        m = LINE.match(line)
        if not m:
            continue
        comm, tid, t, ip, sym, dso = m.groups()
        comm = comm.strip()
        if threads_filter and comm not in threads_filter:
            continue
        total += 1
        dm = re.match(r"^(.*?)(?:\+0x([0-9a-f]+))?$", dso)
        path, off = dm.group(1), dm.group(2)
        if not path.endswith(".aot") or off is None:
            continue
        key = path.rsplit("/", 1)[-1][:12]
        if key not in arts:
            unmapped["other artifact"] += 1
            continue
        g = arts[key].guest(int(off, 16))
        if not g:
            unmapped[key] += 1
            continue
        f = elfs[key].function(g[1], g[0])
        per_lib[key] += 1
        per_func[key][f] += 1
        per_func_thread[(key, f)][comm] += 1
    print("采样 %d 个（%s）" % (total, "线程 " + ",".join(sorted(threads_filter)) if threads_filter else "全部线程"))
    for key, n in per_lib.most_common():
        print("\n== %s（%s）：%.1f%%，%d 个函数有采样" % (libs[key], key, 100 * n / total, len(per_func[key])))
        acc = 0
        for f, c in per_func[key].most_common(top):
            acc += c
            name = elfs[key].symbol(f) or ""
            th = per_func_thread[(key, f)].most_common(2)
            ths = ", ".join("%s %d%%" % (k, round(100 * v / c)) for k, v in th)
            print("  %6.2f%%  累计 %5.1f%%  %#10x  %-40s %s" % (100 * c / total, 100 * acc / n, f, name[:40], ths))
    if unmapped:
        print("\n未能还原：", dict(unmapped))


main()
