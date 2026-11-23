#!/usr/bin/env python3
"""Decodes evdev input_event records from an `strace -xx -e trace=write` log."""
import re
import struct
import sys

TYPES = {0: "SYN", 1: "KEY", 2: "REL", 3: "ABS"}
CODES = {
    (2, 0): "REL_X", (2, 1): "REL_Y", (2, 6): "REL_HWHEEL", (2, 8): "REL_WHEEL",
    (3, 0): "ABS_X", (3, 1): "ABS_Y", (1, 0x110): "BTN_LEFT", (1, 0x111): "BTN_RIGHT",
    (1, 0x112): "BTN_MIDDLE",
}
WRITE = re.compile(r'(\d+)\s+(\d\d:\d\d:\d\d\.\d+) write\((\d+), "((?:\\x[0-9a-f]{2})*)"')
for line in open(sys.argv[1], errors="replace"):
    m = WRITE.match(line)
    if not m:
        continue
    data = bytes.fromhex(m.group(4).replace(chr(92) + "x", ""))
    events = []
    for i in range(0, len(data) - len(data) % 24, 24):
        _, _, kind, code, value = struct.unpack("<qqHHi", data[i:i + 24])
        if kind == 0 and code == 0:
            continue
        name = CODES.get((kind, code), "%s:%d" % (TYPES.get(kind, kind), code))
        events.append("%s=%d" % (name, value))
    print(m.group(2), "tid", m.group(1), "fd", m.group(3), " ".join(events))
