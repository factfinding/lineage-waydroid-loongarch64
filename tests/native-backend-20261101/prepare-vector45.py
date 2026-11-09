from pathlib import Path
b=Path(__file__).parent;s=(b/'generate-vector44.py').read_text();marker='aliases=[(0,1,2),(1,1,2),(2,1,2),(31,31,31)]'
extra='''original_forms=len(forms)
for bits,letter,wideletter in [(8,'b','h'),(16,'h','s'),(32,'s','d')]:
 for width in [64,128]:
  for name in ['saddlp','uaddlp','sadalp','uadalp']:
   add(f'{name} v{{d}}.{width//(bits*2)}{wideletter},v{{n}}.{width//bits}{letter}',name.capitalize(),width,bits,old='adalp' in name)
  if bits<32 or width==128:
   for name in ['saddlv','uaddlv']:
    add(f'{name} {wideletter}{{d}},v{{n}}.{width//bits}{letter}',name.capitalize(),width,bits)
 for high in [False,True]:
  for name in ['addhn','subhn','raddhn','rsubhn']:
   op=name+('2' if high else '')
   add(f'{op} v{{d}}.{(128 if high else 64)//bits}{letter},v{{n}}.{64//bits}{wideletter},v{{m}}.{64//bits}{wideletter}',op.capitalize(),128 if high else 64,bits,bits,binary=True,old=high)
'''
s=s.replace(marker,extra+marker).replace('unified_vector44.inc','unified_vector45.inc').replace('UnifiedVector44','UnifiedVector45').replace('generate-vector44.py','generate-vector45.py')
(b/'generate-vector45.py').write_text(s);(b/'start-vector45.py').write_text((b/'start-vector44.py').read_text().replace('44','45'))
