import re, sys, collections
sys.argv = ["live_misses.py", sys.argv[1]]
src = open("/root/live_misses.py").read().split("# Where JIT regions continue")[0]
exec(src)
order = []
for line in open(perf_map, errors="replace"):
    m = LINE.match(line.rstrip())
    if m and m.group(1) == "lite":
        off = file_offset(int(m.group(2), 16))
        if off is not None:
            order.append(off)
n = len(order)
buckets = 10
at_entry = [0] * buckets
fn_start = [0] * buckets
seen = set()
for k, off in enumerate(order):
    if off in seen:
        continue
    seen.add(off)
    b = min(buckets - 1, k * buckets // n)
    if off in entry_set:
        at_entry[b] += 1
        i = unit_of(off)
        if i is not None and unit_ranges[i][0] == off:
            fn_start[b] += 1
print("lite regions in install order, in tenths: misses at entries (of which at a unit start)")
for b in range(buckets):
    print("  %d0%%-%d0%%: %6d (%6d)" % (b, b + 1, at_entry[b], fn_start[b]))
total = sum(at_entry)
print("total at entries %d, at unit starts %d" % (total, sum(fn_start)))
