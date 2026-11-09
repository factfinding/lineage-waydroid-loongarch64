from pathlib import Path
b=Path(__file__).parent;s=(b/'generate-fp31-oracle.py').read_text()
s=s.replace('scalar fused and S/D divide special-value cubes','general integer-to-FP conversions with every fixed-point scale')
a=s.index('# Full ternary special-value cube');z=s.index('(a.work / "instructions.s")',a)
s=s[:a]+'''# Integer source patterns: extrema, powers of two and neighboring rounding boundaries.
integers=[0,1,2,3,0xffffffffffffffff,0x8000000000000000,0x7fffffffffffffff,
          0xffffffff,0x80000000,0x7fffffff]
for bit in [23,24,31,32,52,53,62,63]:
    for delta in [-3,-2,-1,0,1,2,3]: integers.append(((1<<bit)+delta)&((1<<64)-1))
integers += [(-v)&((1<<64)-1) for v in integers[10:]]
rng=random.Random(0x323232)
integers += [rng.getrandbits(64) for _ in range(128-len(integers))]
assert len(integers)==128
values[1]=integers
for width in [32,64]:
    elem='s' if width==32 else 'd'
    for iw in [32,64]:
        reg='w' if iw==32 else 'x'
        for op in ['scvtf','ucvtf']:
            for fractional in range(iw+1):
                suffix=(',#'+str(fractional)) if fractional else ''
                add(f'{op}_{elem}_{reg}_{fractional}',64,f'{op} {elem}{{d}},{reg}{{n}}'+suffix)
''' + s[z:]
s=s.replace('for d, n, m in [(0, 1, 2), (1, 1, 1), (31, 31, 0)]','for d, n, m in [(0, 1, 2), (1, 1, 1), (31, 31, 0)]')
s=s.replace('.replace(",w31", ",wzr")','.replace(",w31", ",wzr")') # existing x31 normalization covers input.
s=s.replace('block*256;seed<block*256+256','block*8;seed<block*8+8')
s=s.replace('unsigned component=(reg==0?seed>>8:reg==1?seed>>4:reg==2?seed:(seed>>8)+(seed>>4)+seed)&15;\n      U value=values[wide][(component+lane*17)%128];','U value=values[wide][(seed+lane*17+reg*29)%128];')
s=s.replace('UnifiedFp31','UnifiedFp32').replace('generate-fp31-oracle','generate-fp32-oracle').replace('* 16 * 4096','* 16 * 128')
(b/'generate-fp32-oracle.py').write_text(s)
