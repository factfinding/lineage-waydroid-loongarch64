import bisect, collections
jit = []
for line in open('/root/gb-prof/perf.map'):
    p = line.split()
    if len(p) == 3: jit.append((int(p[0], 16), int(p[1], 16)))
jit.sort(); st = [j[0] for j in jit]
c = collections.Counter(); n = 0
for line in open('/root/gb-prof/gb.script'):
    if 'memfd:exec' not in line: continue
    ip = int(line.split()[2], 16)
    i = bisect.bisect_right(st, ip) - 1
    if i >= 0 and ip < jit[i][0] + jit[i][1]: continue
    c[ip] += 1; n += 1
print('unmapped', n)
blocks = collections.Counter()
for ip, k in c.items(): blocks[ip & ~0x7f] += k
for a, k in blocks.most_common(12): print(hex(a), k, f'{k/n:.1%}')
