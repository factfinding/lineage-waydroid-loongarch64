from pathlib import Path
b=Path(__file__).parent;s=(b/'generate-fp32-oracle.py').read_text()
s=s.replace('general integer-to-FP conversions with every fixed-point scale','H/S/D precision conversions, both vector halves and FP controls')
a=s.index('# Integer source patterns:');z=s.index('(a.work / "instructions.s")',a)
s=s[:a]+'''# Exact-width boundaries, including D->H inputs that double-round through S.
for row,width in enumerate([32,64]):
    pack=(lambda x:struct.unpack('<I',struct.pack('<f',x))[0]) if width==32 else (lambda x:struct.unpack('<Q',struct.pack('<d',x))[0])
    frac=23 if width==32 else 52; bias=127 if width==32 else 1023
    inf=((1<<(width-frac-1))-1)<<frac
    v=[0,1,(1<<frac)-1,1<<frac,inf-1,inf,inf+1,inf+(1<<(frac-1))+17]
    for x in [2.**-25,2.**-24,2.**-14,2.**-126,1.,1.+2.**-11,
              1.+2.**-11+2.**-40,1.+2.**-11-2.**-40,65504.,65520.,131008.,131040.]:
        bits=pack(x); v += [bits-1,bits,bits+1]
    v += [x|(1<<(width-1)) for x in v]
    rng=random.Random(0x3300+width);v += [rng.getrandbits(width) for _ in range(128-len(v))]
    assert len(v)==128;values[row]=v
half=[0,1,2,511,512,1023,1024,1025,0x3bff,0x3c00,0x3c01,0x7bff,0x7c00,0x7c01,0x7dff,0x7e00,0x7e01,0x7fff]
half += [x|0x8000 for x in half]
rng=random.Random(0x3316);half += [rng.getrandbits(16) for _ in range(128-len(half))];values.append(half)
for iw,ow in [(32,64),(64,32),(32,16),(64,16),(16,32),(16,64)]:
    names={16:'h',32:'s',64:'d'}
    add(f'fcvt_{iw}_{ow}',iw,'fcvt '+names[ow]+'{d},'+names[iw]+'{n}')
for iw,ow in [(32,16),(16,32),(64,32),(32,64)]:
    names={16:'h',32:'s',64:'d'};count=128//max(iw,ow)
    for high in [False,True]:
        op=('fcvtn' if iw>ow else 'fcvtl')+('2' if high else '')
        dc=count*(2 if high and iw>ow else 1);nc=count*(2 if high and iw<ow else 1)
        add(f'{op}_{iw}_{ow}',iw,f'{op} v{{d}}.{dc}{names[ow]},v{{n}}.{nc}{names[iw]}')
''' + s[z:]
s=s.replace('values[2][128]','values[3][128]').replace('kUnifiedFp32Values[2][128]','kUnifiedFp32Values[3][128]')
s=s.replace('[3][16][16]','[3][64][16]').replace('control<16','control<64')
s=s.replace('unsigned wide=widths[i]==64;', 'unsigned width=widths[i],row=width==16?2:width==64;')
s=s.replace('lane<(wide?2:4)','lane<128/width').replace('values[wide]', 'values[row]')
s=s.replace('if(wide)src[reg*2+lane]=value;else src[reg*2+lane/2]|=value<<((lane%2)*32);','src[reg*2+(lane*width)/64]|=value<<((lane*width)%64);')
s=s.replace('((U)(control>>2)<<24)','((U)((control>>2)&7)<<24)|((U)(control>>5)<<19)')
s=s.replace('* 3 * 16 *', '* 3 * 64 *').replace('for _ in range(16)\n            )','for _ in range(64)\n            )')
s=s.replace('UnifiedFp32','UnifiedFp33').replace('generate-fp32-oracle','generate-fp33-oracle')
(b/'generate-fp33-oracle.py').write_text(s)
