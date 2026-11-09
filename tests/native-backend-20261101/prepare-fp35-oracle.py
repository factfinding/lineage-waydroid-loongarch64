from pathlib import Path
b=Path(__file__).parent;s=(b/'generate-fp32-oracle.py').read_text()
s=s.replace('general integer-to-FP conversions','FP-to-fixed-point integer conversions')
a=s.index('# Integer source patterns:');z=s.index('(a.work / "instructions.s")',a)
s=s[:a]+'''# Cover every legal fractional count, GPR/SIMD destinations and aliases.
for width in [32,64]:
    elem='s' if width==32 else 'd'
    for op in ['fcvtzs','fcvtzu']:
        for iw in [32,64]:
            reg='w' if iw==32 else 'x'
            for fractional in range(1,iw+1):
                add(f'{op}_{reg}_{elem}_{fractional}',width,
                    f'{op} {reg}{{d}},{elem}{{n}},#{fractional}',True)
        for lanes in ([1,2,4] if width==32 else [1,2]):
            for fractional in range(1,width+1):
                dst=elem+'{d}' if lanes==1 else 'v{d}.'+str(lanes)+elem
                src=elem+'{n}' if lanes==1 else 'v{n}.'+str(lanes)+elem
                add(f'{op}_{lanes}{elem}_{fractional}',width,
                    f'{op} {dst},{src},#{fractional}')
''' + s[z:]
s=s.replace('UnifiedFp32','UnifiedFp35').replace('generate-fp32-oracle','generate-fp35-oracle')
(b/'generate-fp35-oracle.py').write_text(s)
