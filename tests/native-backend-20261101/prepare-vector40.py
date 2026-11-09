from pathlib import Path
b=Path(__file__).parent;s=(b/'generate-vector39.py').read_text();marker='aliases=[(0,1,2),(1,1,2),(2,1,2),(31,31,31)]'
extra='''original_forms=len(forms)
for width in [64,128]:
 for bits,letter in [(8,'b'),(16,'h'),(32,'s'),(64,'d')]:
  if width==64 and bits==64:continue
  shape=str(width//bits)+letter
  for name in ['shadd','uhadd','srhadd','urhadd','shsub','uhsub','sabd','uabd','saba','uaba','addp','smaxp','sminp','umaxp','uminp']:
   if bits==64 and name!='addp':continue
   add(f'{name} v{{d}}.{shape},v{{n}}.{shape},v{{m}}.{shape}',name.capitalize(),width,bits,binary=True,old=name in ['saba','uaba'])
  if bits<64 and (bits<32 or width==128):
   for name in ['addv','smaxv','sminv','umaxv','uminv']:
    add(f'{name} {letter}{{d}},v{{n}}.{shape}',name.capitalize(),width,bits)
add('addp d{d},v{n}.2d','Addv',128,64)
'''
s=s.replace(marker,extra+marker)
s=s.replace('unified_vector39.inc','unified_vector40.inc').replace('UnifiedVector39','UnifiedVector40').replace('generate-vector39.py','generate-vector40.py')
(b/'generate-vector40.py').write_text(s);s=(b/'start-vector39.py').read_text().replace('39','40');(b/'start-vector40.py').write_text(s)
