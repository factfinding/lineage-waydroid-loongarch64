from pathlib import Path
b=Path(__file__).parent;s=(b/'generate-vector45.py').read_text();marker='aliases=[(0,1,2),(1,1,2),(2,1,2),(31,31,31)]'
extra='''original_forms=len(forms)
for bits,letter in [(8,'b'),(16,'h'),(32,'s'),(64,'d')]:
 for width in ([bits,64,128] if bits<64 else [64,128]):
  scalar=width==bits
  dst=letter+'{d}' if scalar else 'v{d}.'+str(width//bits)+letter
  src=letter+'{n}' if scalar else 'v{n}.'+str(width//bits)+letter
  rhs=letter+'{m}' if scalar else 'v{m}.'+str(width//bits)+letter
  for name in ['sqshl','uqshl','sqrshl','uqrshl']:
   add(f'{name} {dst},{src},{rhs}',name.capitalize(),width,bits,binary=True)
'''
s=s.replace(marker,extra+marker).replace('unified_vector45.inc','unified_vector46.inc').replace('UnifiedVector45','UnifiedVector46').replace('generate-vector45.py','generate-vector46.py')
(b/'generate-vector46.py').write_text(s);(b/'start-vector46.py').write_text((b/'start-vector45.py').read_text().replace('45','46'))
s=(b/'generate-vector39-oracle.py').read_text().replace('352','176').replace('360','180').replace('op<8','op<4').replace('(16+op)*4','(8+op)*4').replace('Vector39','Vector46').replace('65536','32768')
(b/'generate-vector46-oracle.py').write_text(s);(b/'start-vector46-oracle.py').write_text((b/'start-vector39-oracle.py').read_text().replace('39','46'))
