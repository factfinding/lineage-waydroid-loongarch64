from pathlib import Path
b=Path(__file__).parent
s=(b/'oracle-generation-reference31.txt').read_text().split('#!/usr/bin/env python3')[2]
s='#!/usr/bin/env python3'+s
start=s.index('if a.normal_inputs:\n    add("fcvtn_half"');end=s.index('(a.work / "instructions.s").write_text(',start)
s=s[:start]+'''# Full ternary special-value cube in each of the 16 control modes.
for width, frac, bias in [(32,23,127),(64,52,1023)]:
    sign=1<<(width-1); inf=((1<<(width-frac-1))-1)<<frac; one=bias<<frac
    values[width==64][:16]=[0,sign,one,one|sign,inf,inf|sign,inf+1,(inf+1)|sign,
        inf+(1<<(frac-1))+31,(inf+(1<<(frac-1))+31)|sign,1<<frac,(1<<frac)-1,
        1,sign|1,inf-1,one+1]
for width in [32,64]:
    elem='s' if width==32 else 'd'
    for op in ['fmadd','fmsub','fnmadd','fnmsub']:
        add(op+'_'+elem,width,f'{op} {elem}{{d}},{elem}{{n}},{elem}{{m}},{elem}0')
    for shape in ([elem,'2s','4s'] if width==32 else [elem,'2d']):
        scalar=shape==elem
        d=elem+'{d}' if scalar else 'v{d}.'+shape
        n=elem+'{n}' if scalar else 'v{n}.'+shape
        m=elem+'{m}' if scalar else 'v{m}.'+shape
        add('fdiv_'+shape,width,f'fdiv {d},{n},{m}')
'''+s[end:]
s=s.replace('seed=block*8;seed<block*8+8','seed=block*256;seed<block*256+256')
s=s.replace('U value=values[wide][(seed+lane*17+reg*29)%128];','''unsigned component=(reg==0?seed>>8:reg==1?seed>>4:reg==2?seed:(seed>>8)+(seed>>4)+seed)&15;
      U value=values[wide][(component+lane*17)%128];''')
s=s.replace('tests/math-coverage/generate-fp-oracle.py','tests/native-backend-20261101/generate-fp31-oracle.py').replace('MathFp','UnifiedFp31')
s=s.replace('executions=len(entries) * 3 * 16 * 128','executions=len(entries) * 3 * 16 * 4096')
s=s.replace('a.output.write_text(text)','''a.output.write_text(text)
import hashlib
provenance={name:run([tool,'--version']).decode().splitlines()[0] for name,tool in [('gnu',a.gnu_prefix+'as'),('llvm','llvm-mc-20'),('qemu',a.qemu),('clang',a.clang)]}
provenance['sha256']=hashlib.sha256(a.output.read_bytes()).hexdigest()
(a.work/'provenance.json').write_text(json.dumps(provenance,indent=2)+'\\n')''')
(b/'generate-fp31-oracle.py').write_text(s)
