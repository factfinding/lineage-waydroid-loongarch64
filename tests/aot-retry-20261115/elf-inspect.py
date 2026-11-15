#!/usr/bin/env python3
"""Read-only: show why aot::ElfInput finds no roots in the three failing
libraries. Prints section-header presence, defined STT_FUNC symbols in
.dynsym/.symtab, and the dynamic-segment roots (DT_INIT, DT_INIT_ARRAY,
DT_FINI_ARRAY, exported functions via DT_SYMTAB) that the compiler ignores."""
import os
import struct
import subprocess
import zipfile

pid = subprocess.run(["lxc-info", "-P", "/var/lib/waydroid/lxc", "-n", "waydroid", "-pH"],
                     capture_output=True, text=True).stdout.strip()
ROOT = f"/proc/{pid}/root"


def find(package, rel):
    base = ROOT + "/data/app"
    for top in os.listdir(base):
        for d in os.listdir(os.path.join(base, top)):
            if d.startswith(package + "-"):
                return os.path.join(base, top, d, rel)


def apk_member(apk, name):
    with open(apk, "rb") as f:
        z = zipfile.ZipFile(f)
        info = z.getinfo(name)
        f.seek(info.header_offset)
        nlen, xlen = struct.unpack_from("<HH", f.read(30), 26)
        f.seek(info.header_offset + 30 + nlen + xlen)
        return f.read(info.file_size)


def inspect(label, b):
    print(f"== {label}: {len(b)} bytes")
    (e_type, e_machine, _, e_entry, e_phoff, e_shoff, _, _, e_phentsize, e_phnum,
     e_shentsize, e_shnum, _) = struct.unpack_from("<HHIQQQIHHHHHH", b, 16)
    print(f"   e_type={e_type} e_entry={e_entry:#x} phnum={e_phnum} shnum={e_shnum} shoff={e_shoff:#x}")
    loads, dyn = [], None
    for i in range(e_phnum):
        p_type, p_flags, p_offset, p_vaddr, _, p_filesz, p_memsz, _ = struct.unpack_from(
            "<IIQQQQQQ", b, e_phoff + i * 56)
        if p_type == 1:
            loads.append((p_vaddr, p_offset, p_filesz, p_flags))
            print(f"   LOAD vaddr={p_vaddr:#x} filesz={p_filesz:#x} flags={'X' if p_flags & 1 else '-'}{'W' if p_flags & 2 else '-'}")
        if p_type == 2:
            dyn = (p_offset, p_filesz)

    def off(v):
        for vaddr, offset, size, _ in loads:
            if vaddr <= v < vaddr + size:
                return offset + v - vaddr

    def exe(v):
        return any(vaddr <= v < vaddr + size and flags & 1 for vaddr, _, size, flags in loads)

    funcs = 0
    if e_shnum and e_shoff + e_shnum * 64 <= len(b):
        for i in range(e_shnum):
            _, sh_type, _, _, sh_offset, sh_size, _, _, _, sh_entsize = struct.unpack_from(
                "<IIQQQQIIQQ", b, e_shoff + i * 64)
            if sh_type in (2, 11):
                for j in range(0, sh_size, 24):
                    _, st_info, _, st_shndx, st_value, _ = struct.unpack_from("<IBBHQQ", b, sh_offset + j)
                    if st_info & 0xf == 2 and st_shndx != 0:
                        funcs += 1
    print(f"   section-header STT_FUNC roots: {funcs}")
    if not dyn:
        print("   no PT_DYNAMIC")
        return
    tags = {}
    for j in range(0, dyn[1], 16):
        tag, val = struct.unpack_from("<qQ", b, dyn[0] + j)
        if tag == 0:
            break
        tags.setdefault(tag, val)
    roots = set()
    if 12 in tags:  # DT_INIT
        roots.add(tags[12])
    for arr, size in ((25, 27), (26, 28)):  # INIT_ARRAY, FINI_ARRAY
        if arr in tags and off(tags[arr]) is not None:
            for k in range(0, tags.get(size, 0), 8):
                v = struct.unpack_from("<Q", b, off(tags[arr]) + k)[0]
                if v:
                    roots.add(v)
    array_roots = len([r for r in roots if exe(r)])
    dynsym = 0
    if 6 in tags and 5 in tags and off(tags[6]) is not None:  # DT_SYMTAB, DT_STRTAB
        start, end = off(tags[6]), off(tags[5])
        names = []
        for j in range(start, end if end > start else start, 24):
            st_name, st_info, _, st_shndx, st_value, _ = struct.unpack_from("<IBBHQQ", b, j)
            if st_info & 0xf == 2 and st_shndx != 0 and exe(st_value):
                dynsym += 1
                s = off(tags[5]) + st_name
                names.append(b[s:b.index(b"\0", s)].decode(errors="replace"))
        print(f"   PT_DYNAMIC exported functions: {dynsym} {names[:6]}")
    print(f"   PT_DYNAMIC init/fini roots in executable segments: {array_roots}"
          f" (relocated arrays read as 0 until load: {sum(1 for r in roots if not r)})")
    if 25 in tags:
        print(f"   DT_INIT_ARRAY size {tags.get(27, 0)} bytes (values come from relocations when 0 here)")


clash = find("com.supercell.clashroyale", "lib/arm64/libapp.so")
inspect("clashroyale libapp.so", open(clash, "rb").read())
yt = find("com.google.android.youtube", "split_config.arm64_v8a.apk")
for name in ["lib/arm64-v8a/librenderer_gl_android.so", "lib/arm64-v8a/librenderer_gl_android_v1.so",
             "lib/arm64-v8a/librive-android.so"]:
    inspect("youtube " + name.split("/")[-1], apk_member(yt, name))
