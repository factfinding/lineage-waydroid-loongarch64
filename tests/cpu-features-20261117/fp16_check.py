#!/usr/bin/env python3
"""Checks fp16_round output against exact rational arithmetic rounded to
binary16 in each Arm rounding mode (0 RN, 1 RP, 2 RM, 3 RZ). NaN results
must be quiet; operations producing them are counted separately."""
import struct
import sys
from fractions import Fraction


def decode(bits, ebits, mbits):
    sign = bits >> (ebits + mbits) & 1
    e = bits >> mbits & ((1 << ebits) - 1)
    m = bits & ((1 << mbits) - 1)
    bias = (1 << (ebits - 1)) - 1
    if e == (1 << ebits) - 1:
        return ("nan" if m else ("-inf" if sign else "inf"))
    v = Fraction(m, 1 << mbits) * Fraction(2) ** (1 - bias) if e == 0 else \
        Fraction((1 << mbits) + m, 1 << mbits) * Fraction(2) ** (e - bias)
    return -v if sign else v, sign


def to_half(value, sign, mode):
    """Exact Fraction -> binary16 bits under mode."""
    neg = value < 0 or (value == 0 and sign)
    x = abs(value)
    s = 0x8000 if neg else 0
    if x == 0:
        return s
    # find exponent: x = q * 2^(e-10) with q in [1024, 2048) for normals
    e = 15
    while x >= Fraction(2) ** (e - 14) and e < 40:
        e += 1
    while e > -30 and x < Fraction(2) ** (e - 15):
        e -= 1
    he = e  # biased exponent candidate with x in [2^(he-15), 2^(he-14))
    if he < 1:
        scale = Fraction(2) ** (-24)  # subnormal ulp
        he = 0
    else:
        scale = Fraction(2) ** (he - 25)
    q = x / scale
    fl = q.numerator // q.denominator
    rem = q - fl
    if mode == 0:
        up = rem > Fraction(1, 2) or (rem == Fraction(1, 2) and fl & 1)
    elif mode == 1:
        up = rem > 0 and not neg
    elif mode == 2:
        up = rem > 0 and neg
    else:
        up = False
    fl += up
    if he == 0:
        return s | fl
    if fl == 2048:
        fl = 1024
        he += 1
    if he >= 31:
        inf = mode == 0 or (mode == 1 and not neg) or (mode == 2 and neg)
        return s | (0x7c00 if inf else 0x7bff)
    return s | (he << 10) | (fl & 0x3ff)


bad = total = nans = 0
for line in open(sys.argv[1]):
    p = line.split()
    op, mode = p[0], int(p[1])
    if op in ("add", "mul"):
        a, b, got = (int(x, 16) for x in p[2:])
        (va, sa), (vb, sb) = decode(a, 5, 10), decode(b, 5, 10)
        v = va + vb if op == "add" else va * vb
        # exact zero sign: add of opposite signs -> +0 (RM: -0); mul -> xor
        if v == 0:
            if op == "mul":
                sign = sa ^ sb
            else:
                sign = (sa & sb) if not (sa ^ sb) else (1 if mode == 2 else 0)
        else:
            sign = 1 if v < 0 else 0
        want = to_half(v, sign, mode)
    else:
        src, got = int(p[2], 16), int(p[3], 16)
        d = decode(src, 8, 23) if op == "cvts" else decode(src, 11, 52)
        if isinstance(d, str):
            nans += 1
            if d == "nan" and (got & 0x7e00) != 0x7e00:
                print("NaN not quiet:", line.strip())
                bad += 1
            continue
        v, sign = d
        want = to_half(v, sign, mode)
    total += 1
    if want != got:
        bad += 1
        if bad <= 15:
            print(f"MISMATCH {line.strip()} want {want:04x}")
print(f"{total} checked, {bad} mismatches, {nans} NaN/Inf conversions")
