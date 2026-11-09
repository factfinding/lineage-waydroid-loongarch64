from pathlib import Path
b=Path(__file__).parent;s=(b/'generate-vector42.py').read_text();marker='aliases=[(0,1,2),(1,1,2),(2,1,2),(31,31,31)]'
extra='''original_forms=len(forms)
for bits,letter,wideletter in [(8,'b','h'),(16,'h','s'),(32,'s','d')]:
 for mode in ['scalar','low','high']:
  high=mode=='high';scalar=mode=='scalar';suffix='2' if high else ''
  dst=letter+'{d}' if scalar else 'v{d}.'+str((128 if high else 64)//bits)+letter
  src=wideletter+'{n}' if scalar else 'v{n}.'+str(64//bits)+wideletter
  for name in ['sqxtn','uqxtn','sqxtun','sqshrn','uqshrn','sqrshrn','uqrshrn','sqshrun','sqrshrun']:
   op=name+suffix
   for shift in ([0] if 'xt' in name else range(1,bits+1)):
    asm=f'{op} {dst},{src}'+(f',#{shift}' if shift else '')
    add(asm,op.capitalize(),bits if scalar else 128 if high else 64,bits,shift,old=high)
'''
s=s.replace(marker,extra+marker).replace('unified_vector42.inc','unified_vector43.inc').replace('UnifiedVector42','UnifiedVector43').replace('generate-vector42.py','generate-vector43.py')
(b/'generate-vector43.py').write_text(s);(b/'start-vector43.py').write_text((b/'start-vector42.py').read_text().replace('42','43'))
