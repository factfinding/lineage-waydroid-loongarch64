import re, sys, collections, struct
sys.argv = ["live_misses.py", sys.argv[1]]
src = open("/root/live_misses.py").read().split("# Where JIT regions continue")[0]
exec(src)
text_maps = [l for l in open("/proc/%s/maps" % pid) if l.rstrip().endswith("/libyuanshen.so")]
print("libyuanshen.so mappings:")
for l in text_maps:
    f = l.split()
    print("  ", f[0], f[1], f[2])
miss_units = collections.Counter()
for off in lite:
    if off in entry_set:
        i = unit_of(off)
        if i is not None:
            miss_units[i] += 1
mem = open("/proc/%s/mem" % pid, "rb")
def live(off, size):
    for lo, hi, moff in maps:
        if moff <= off and off + size <= moff + (hi - lo):
            mem.seek(lo + off - moff)
            return mem.read(size)
    return None
def compare(units):
    differ = unreadable = 0
    changed_bytes = 0
    for i in units:
        start, size = unit_ranges[i]
        b = live(start, size)
        if b is None:
            unreadable += 1
            continue
        f = code[start:start + size]
        if b != f:
            differ += 1
            changed_bytes += sum(1 for x, y in zip(b, f) if x != y)
    return differ, unreadable, changed_bytes
d, u, c = compare(miss_units)
print("units with misses at entries: %d; live code differs from the file in %d, unreadable %d, changed bytes %d" % (len(miss_units), d, u, c))
import random
random.seed(1)
sample = random.sample(range(units), 5000)
d2, u2, c2 = compare(sample)
print("random 5000 units: live code differs in %d, unreadable %d" % (d2, u2))
