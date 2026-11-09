from pathlib import Path
b=Path(__file__).parent;s=(b/'generate-vector40.py').read_text();marker='aliases=[(0,1,2),(1,1,2),(2,1,2),(31,31,31)]'
extra='''original_forms=len(forms)
for bits,letter in [(8,'b'),(16,'h'),(32,'s'),(64,'d')]:
 for width in [64,128]:
  shape=str(width//bits)+letter
  for name in ['sshl','ushl','srshl','urshl']:
   if bits==64 and width==64:asm=f'{name} d{{d}},d{{n}},d{{m}}'
   else:asm=f'{name} v{{d}}.{shape},v{{n}}.{shape},v{{m}}.{shape}'
   add(asm,name.capitalize(),width,bits,binary=True)
'''
s=s.replace(marker,extra+marker).replace('unified_vector40.inc','unified_vector41.inc').replace('UnifiedVector40','UnifiedVector41').replace('generate-vector40.py','generate-vector41.py')
(b/'generate-vector41.py').write_text(s);(b/'start-vector41.py').write_text((b/'start-vector40.py').read_text().replace('40','41'))
