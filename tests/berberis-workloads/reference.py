#!/usr/bin/env python3
# Copyright (C) 2026 The Android Open Source Project
# SPDX-License-Identifier: Apache-2.0
"""Independent results for the freestanding native-code workload matrix."""
import json

MASK = (1 << 32) - 1
NAMES = ('decimal_parse', 'hash_bytes', 'rle_expand', 'pointer_chase',
         'vector_mix', 'float_dot', 'indirect_calls', 'atomic_update')


def expected_results():
    data = [(i * 73 + 19) & 255 for i in range(2048)]
    hashed = 2166136261
    for byte in data:
        hashed = ((hashed ^ byte) * 16777619) & MASK
    decoded = [data[2 * i + 1] for i in range(256)
               for _ in range((data[2 * i] & 7) + 1)]
    pointer, pointer_sum = 0, 0
    for _ in range(4096):
        pointer = (pointer * 5 + 1) & 255
        pointer_sum += pointer
    vector = [1, 2, 3, 4]
    inputs = [(i * 2654435761 + 17) & MASK for i in range(256)]
    for _ in range(16):
        for i in range(0, 256, 4):
            for lane in range(4):
                v = ((vector[lane] + inputs[i + lane]) & MASK) ^ (inputs[i + lane] >> 3)
                vector[lane] = ((v << 1) | (v >> 31)) & MASK
    calls = 1
    for byte in data[:1024]:
        calls = ((calls + 7, (calls << 3) ^ (calls >> 5),
                  calls * 33 + 1, calls ^ 0x5a5a5a5a)[byte & 3]) & MASK
    atomic, atomic_sum = 0, 0
    for i in range(512):
        atomic_sum += atomic
        atomic += i & 7
    # All float inputs/products/sums are exactly representable binary quarters.
    dot = 16 * sum((i & 15) * ((255 - i) & 15) for i in range(256)) // 4
    return dict(zip(NAMES, [32 * sum([12345, 6789, 42, 987654, 0, 314159, 271828, 65535]),
                           hashed, sum((i + 1) * b for i, b in enumerate(decoded)),
                           pointer_sum, sum(vector), dot, calls, atomic_sum ^ atomic]))


if __name__ == '__main__':
    print(json.dumps(expected_results(), indent=2))
