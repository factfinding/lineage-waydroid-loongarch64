#!/usr/bin/env python3
"""Read-only: candidate AOT roots of an ARM64 ELF from two loader-visible
sources that survive stripping: the .eh_frame_hdr search table (one entry per
function with unwind information) and R_AARCH64_RELATIVE relocations of the
Android packed formats (APS2 DT_ANDROID_REL/RELA, in-place addends for REL).
Optionally checks how many JIT region starts of a perf map fall into a
function that starts at an .eh_frame_hdr entry.
Usage: elf_roots.py LIB [PERF_MAP LIB_NAME LOAD_BASE]"""
import bisect
import struct
import sys

data = open(sys.argv[1], "rb").read()
phoff, = struct.unpack_from("<Q", data, 0x20)
phnum, = struct.unpack_from("<H", data, 0x38)
loads, execs, dynamic, eh = [], [], None, None
for i in range(phnum):
    p_type, p_flags, p_offset, p_vaddr, _, p_filesz, p_memsz = struct.unpack_from("<IIQQQQQ", data, phoff + i * 56)
    if p_type == 1:
        loads.append((p_offset, p_vaddr, p_filesz))
        if p_flags & 1:
            execs.append((p_vaddr, p_filesz))
    elif p_type == 2:
        dynamic = (p_offset, p_filesz)
    elif p_type == 0x6474e550:
        eh = (p_offset, p_vaddr, p_filesz)
print("PT_GNU_EH_FRAME:", eh and (hex(eh[1]), eh[2]))


def at(va, size=8):
    for o, v, n in loads:
        if v <= va and va + size <= v + n:
            return o + va - v
    return None


def is_exec(va):
    return not (va & 3) and any(v <= va < v + n for v, n in execs)


functions = []
if eh:
    off, va, size = eh
    version, ptr_enc, count_enc, table_enc = data[off:off + 4]
    print(f"eh_frame_hdr version {version} encodings ptr 0x{ptr_enc:x} count 0x{count_enc:x} table 0x{table_enc:x}")
    pos = off + 4
    # eh_frame_ptr: usually pcrel|sdata4 (0x1b); fde_count: udata4 (0x03).
    pos += 4 if ptr_enc & 0x0f in (0x03, 0x0b) else 8
    count, = struct.unpack_from("<I", data, pos)
    pos += 4
    if table_enc == 0x3b:  # datarel | sdata4, relative to the start of .eh_frame_hdr
        for i in range(count):
            initial, fde = struct.unpack_from("<ii", data, pos + i * 8)
            functions.append(va + initial)
    print(f"eh_frame_hdr functions: {count}, inside executable segments {sum(map(is_exec, functions))}")
functions.sort()

tags = {}
for off in range(dynamic[0], dynamic[0] + dynamic[1], 16):
    tag, val = struct.unpack_from("<qQ", data, off)
    if tag == 0:
        break
    tags[tag] = val
relative = set()
for rel_tag, size_tag, rela in ((0x60000011, 0x60000012, False), (0x60000013, 0x60000014, True)):
    if rel_tag not in tags:
        continue
    base = at(tags[rel_tag], tags[size_tag])
    blob = data[base:base + tags[size_tag]]
    assert blob[:4] == b"APS2", blob[:4]
    pos = 4

    def sleb():
        global pos
        result = shift = 0
        while True:
            b = blob[pos]
            pos += 1
            result |= (b & 0x7f) << shift
            shift += 7
            if not b & 0x80:
                if b & 0x40:
                    result -= 1 << shift
                return result

    count, offset = sleb(), sleb()
    info = addend = 0
    while count > 0:
        group_size, flags = sleb(), sleb()
        by_info, by_delta, by_addend, has_addend = flags & 1, flags & 2, flags & 4, flags & 8
        delta = sleb() if by_delta else 0
        if by_info:
            info = sleb()
        if has_addend and by_addend:
            addend += sleb()
        elif not has_addend:
            addend = 0
        for _ in range(group_size):
            offset += delta if by_delta else sleb()
            if not by_info:
                info = sleb()
            if has_addend and not by_addend:
                addend += sleb()
            if info & 0xffffffff == 1027:
                o = at(offset)
                value = addend if rela else (struct.unpack_from("<Q", data, o)[0] if o is not None else None)
                if value is not None and is_exec(value):
                    relative.add(value)
        count -= group_size
fset = set(functions)
print(f"RELATIVE targets inside executable segments: {len(relative)}, of which eh_frame function starts "
      f"{len(relative & fset)}")

if len(sys.argv) > 4:
    perf_map, name, load_base = sys.argv[2], sys.argv[3], int(sys.argv[4], 16)
    total = inside = 0
    for line in open(perf_map, errors="replace"):
        p = line.split()
        if len(p) >= 3 and (name + "_") in p[2] and "_0x" in p[2]:
            pc = int(p[2].split("_0x")[-1].split("+")[0], 16) - load_base
            total += 1
            i = bisect.bisect_right(functions, pc) - 1
            if i >= 0 and (i + 1 == len(functions) or pc < functions[i + 1]):
                inside += 1
    print(f"JIT region starts inside an eh_frame function: {inside}/{total} ({inside / max(total, 1):.1%})")
