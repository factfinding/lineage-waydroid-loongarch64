import collections, sys
sys.argv = ["other_misses.py"] + sys.argv[1:]
src = open("/root/other_misses.py").read().split("features = collections.Counter()")[0]
exec(src)
def ldst(w):
    if (w & 0x3f000000) == 0x08000000:
        o2, l, o1, o0 = (w >> 23) & 1, (w >> 22) & 1, (w >> 21) & 1, (w >> 15) & 1
        if o2 == 1 and o1 == 0: return "LDAR/STLR (acquire/release)"
        if o1 == 0: return ("LDXR/LDAXR" if l else "STXR/STLXR") + " (exclusive)"
        return ("LDXP" if l else "STXP") + " (exclusive pair)"
    if (w & 0x3b200c00) == 0x38200000: return "LSE atomic (LDADD/SWP/...)"
    if (w & 0x3fa07c00) == 0x08a07c00: return "CAS"
    if (w & 0x3a000000) == 0x28000000: return "LDP/STP"
    if (w & 0x3b000000) == 0x39000000: return "LDR/STR (unsigned offset)"
    if (w & 0x3b200000) == 0x38200000: return "LDR/STR (register offset)"
    if (w & 0x3b200000) == 0x38000000: return "LDR/STR (pre/post index, unscaled)"
    if (w & 0x3b000000) == 0x18000000: return "LDR (literal)"
    if (w & 0xbf000000) == 0x0c000000 or (w & 0xbf000000) == 0x0d000000: return "SIMD load/store structure"
    return "other load/store"
kinds = collections.Counter()
inside = collections.Counter()
for off in others:
    if off in forward_targets: continue
    w = word(off - 4)
    if w is not None and (w & 0x0a000000) == 0x08000000:
        k = ldst(w)
        kinds[k] += 1
        if covered(off): inside[k] += 1
total = sum(kinds.values())
print("load/store before a non-branch-target miss: %d" % total)
for k, n in kinds.most_common():
    print("  %6d %5.1f%%  %s (inside another JIT region: %d)" % (n, 100.0 * n / total, k, inside[k]))
