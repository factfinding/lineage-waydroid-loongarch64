#!/usr/bin/env python3
"""Minimal RFB client: fetch full frames from wayvnc's unix socket and report
how many distinct colors they contain (1-2 means a blank background)."""
import socket
import struct
import sys
import time

s = socket.socket(socket.AF_UNIX)
s.connect(sys.argv[1])
s.settimeout(8)


def recv(n):
    b = b""
    while len(b) < n:
        c = s.recv(n - len(b))
        if not c:
            raise EOFError
        b += c
    return b


recv(12)
s.sendall(b"RFB 003.008\n")
n = recv(1)[0]
recv(n)
s.sendall(bytes([1]))
recv(4)
s.sendall(bytes([1]))
w, h = struct.unpack(">HH", recv(4))
recv(16)
recv(struct.unpack(">I", recv(4))[0])
for i in range(3):
    s.sendall(struct.pack(">BBHHHH", 3, 0, 0, 0, w, h))  # full, non-incremental
    try:
        assert recv(1)[0] == 0
        recv(1)
        colors = set()
        for _ in range(struct.unpack(">H", recv(2))[0]):
            x, y, rw, rh, enc = struct.unpack(">HHHHi", recv(12))
            data = recv(rw * rh * 4)
            colors.update(data[k:k + 3] for k in range(0, len(data), 4 * 97))
        print(f"frame {i}: {w}x{h}, {len(colors)} distinct colors (sampled)")
    except (socket.timeout, EOFError, AssertionError) as e:
        print(f"frame {i}: none ({type(e).__name__})")
    time.sleep(2)
