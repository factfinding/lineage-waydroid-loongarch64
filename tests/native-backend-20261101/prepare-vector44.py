from pathlib import Path
b=Path(__file__).parent;s=(b/'generate-vector43.py').read_text();marker='aliases=[(0,1,2),(1,1,2),(2,1,2),(31,31,31)]'
extra='''original_forms=len(forms)
for bits,letter in [(8,'b'),(16,'h'),(32,'s'),(64,'d')]:
 for width in ([bits,64,128] if bits<64 else [64,128]):
  scalar=width==bits
  dst=letter+'{d}' if scalar else 'v{d}.'+str(width//bits)+letter
  src=letter+'{n}' if scalar else 'v{n}.'+str(width//bits)+letter
  for name in ['sqshl','uqshl','sqshlu']:
   for shift in range(bits):
    add(f'{name} {dst},{src},#{shift}',name.capitalize()+'Immediate',width,bits,shift)
'''
s=s.replace(marker,extra+marker).replace('unified_vector43.inc','unified_vector44.inc').replace('UnifiedVector43','UnifiedVector44').replace('generate-vector43.py','generate-vector44.py')
(b/'generate-vector44.py').write_text(s);(b/'start-vector44.py').write_text((b/'start-vector43.py').read_text().replace('43','44'))
