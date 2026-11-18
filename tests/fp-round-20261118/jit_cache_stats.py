#!/usr/bin/env python3
"""Read-only statistics of Berberis persistent JIT caches (v3 shards, v2
history): fill per shard, records kept, and recently used keys (history)
that are no longer in any shard, i.e. evicted by the disk quota."""
import os
import struct
import sys

SHARD_FORMAT = 0x3348533436414c42
HISTORY_FORMAT = 0x3250483436414c42
HEADER, ENTRY, MAX_HISTORY = 88, 272, 16384
ROOT = "/home/noctis/.local/share/waydroid/data/data"


def shard_keys(path):
    data = open(path, "rb").read()
    keys, offset, segments, payload = {}, 0, 0, 0
    while offset + HEADER <= len(data) and segments < 64:
        fmt, count, size = struct.unpack_from("<QQQ", data, offset)
        if fmt != SHARD_FORMAT or size < HEADER or offset + size > len(data):
            break
        for i in range(count):
            e = offset + HEADER + i * ENTRY
            key = data[e:e + 32]
            packed, raw = struct.unpack_from("<QQ", data, e + 40)
            keys[key] = (packed, raw)
        offset += size
        segments += 1
    return keys, segments, len(data)


def history_keys(path):
    try:
        data = open(path, "rb").read()
    except OSError:
        return []
    fmt, count = struct.unpack_from("<QQ", data, 0)
    if fmt != HISTORY_FORMAT:
        return []
    return [data[48 + i * 32:80 + i * 32] for i in range(count)]


def report(package, disk_mb=128):
    d = f"{ROOT}/{package}/code_cache/berberis-la64"
    shard_bytes = (disk_mb * 1024 * 1024 - 2 * (80 + MAX_HISTORY * 32)) // 64
    keys, sizes, segs = {}, [], []
    for i in range(64):
        p = f"{d}/v3-{i:02x}.bin"
        if not os.path.exists(p):
            sizes.append(0)
            continue
        k, s, n = shard_keys(p)
        keys.update(k)
        sizes.append(n)
        segs.append(s)
    history = history_keys(f"{d}/v2-history.bin")
    present = [k in keys for k in history]
    n = len(history)
    fills = sorted(s / shard_bytes for s in sizes)
    print(f"== {package}")
    print(f"  shards {sum(1 for s in sizes if s)}/64, total {sum(sizes) / 2**20:.1f} MiB, "
          f"shard quota {shard_bytes / 2**20:.2f} MiB, fill min/median/max "
          f"{fills[0]:.2f}/{fills[32]:.2f}/{fills[-1]:.2f}, "
          f"shards >= 0.74 full: {sum(1 for f in fills if f >= 0.74)}")
    raw = sum(r for _, r in keys.values())
    packed = sum(p for p, _ in keys.values())
    print(f"  records kept {len(keys)}, payload packed {packed / 2**20:.1f} MiB "
          f"(raw {raw / 2**20:.1f} MiB), segments per shard max {max(segs) if segs else 0}")
    if n:
        missing = n - sum(present)
        print(f"  history {n}/{MAX_HISTORY} keys (oldest first); missing from shards {missing} "
              f"({missing / n:.1%})")
        for lo, hi in ((0, 0.25), (0.25, 0.5), (0.5, 0.75), (0.75, 1.0)):
            part = present[int(lo * n):int(hi * n)]
            print(f"    history {int(lo * 100):3d}-{int(hi * 100):3d}% (newer ->): "
                  f"missing {part.count(False) / max(len(part), 1):.1%}")


for package in sys.argv[1:]:
    report(package)
