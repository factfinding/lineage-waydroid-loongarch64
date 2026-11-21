#!/usr/bin/env python3
"""On the device host as root: for the guest libc mapping of a few container
processes, the device and inode from the PROCMAP_QUERY ioctl, from the text of
/proc/PID/maps, and from stat through the process's own root. Read-only."""
import fcntl
import os
import struct
import subprocess

FMT = "<9Q4I2Q"  # struct procmap_query, 104 bytes
assert struct.calcsize(FMT) == 104
PROCMAP_QUERY = (3 << 30) | (104 << 16) | (ord("f") << 8) | 17
TARGET = "/system/lib64/arm64/libc.so"


def query(pid, address):
    name = bytearray(4096)
    buf = bytearray(struct.pack(FMT, 104, 0, address, 0, 0, 0, 0, 0, 0, 0, 0,
                                len(name), 0, 0, 0))
    # vma_name_addr must point at writable memory; use a ctypes buffer.
    import ctypes
    cname = (ctypes.c_char * 4096)()
    struct.pack_into("<Q", buf, 88, ctypes.addressof(cname))
    with open(f"/proc/{pid}/maps", "rb") as maps:
        fcntl.ioctl(maps.fileno(), PROCMAP_QUERY, buf)
    v = struct.unpack(FMT, bytes(buf))
    start, end, inode, major, minor, name_size = v[3], v[4], v[8], v[9], v[10], v[11]
    return start, end, inode, major, minor, cname.value.decode()


pids = subprocess.run(["pgrep", "-f", "com.android.vending|com.google.android.gms"],
                      capture_output=True, text=True).stdout.split()[:3]
for pid in pids:
    text = None
    for line in open(f"/proc/{pid}/maps"):
        if line.rstrip().endswith("arm64/libc.so"):
            text = line.split()
            break
    if not text:
        continue
    address = int(text[0].split("-")[0], 16)
    start, end, inode, major, minor, name = query(pid, address)
    st = os.stat(f"/proc/{pid}/root{TARGET}")
    print(f"pid {pid}: text maps {text[3]} ino {text[4]} | PROCMAP_QUERY "
          f"{major:02x}:{minor:02x} ino {inode} name {name} | stat "
          f"{os.major(st.st_dev):02x}:{os.minor(st.st_dev):02x} ino {st.st_ino}")
