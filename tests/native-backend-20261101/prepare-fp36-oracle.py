from pathlib import Path
b=Path(__file__).parent;s=(b/'generate-fp32-oracle.py').read_text();a=s.index('# Integer source patterns:');z=s.index('(a.work / "instructions.s")',a)
s=s[:a]+'''for op in ['fmaxv','fminv','fmaxnmv','fminnmv']:
    add(op,32,op+' s{d},v{n}.4s')
for width in [32,64]:
    elem='s' if width==32 else 'd'
    for op in ['fmaxp','fminp','fmaxnmp','fminnmp']:
        add(f'{op}_{elem}',width,op+' '+elem+'{d},v{n}.2'+elem)
''' + s[z:]
s=s.replace('UnifiedFp32','UnifiedFp36').replace('generate-fp32-oracle','generate-fp36-oracle').replace('general integer-to-FP conversions with every fixed-point scale','scalar pairwise and vector floating-point reductions')
(b/'generate-fp36-oracle.py').write_text(s)
s=(b/'start-oracle35.py').read_text().replace('35','36');(b/'start-oracle36.py').write_text(s)
