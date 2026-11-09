from pathlib import Path
b=Path(__file__).parent;s=(b/'generate-vector41.py').read_text();marker='aliases=[(0,1,2),(1,1,2),(2,1,2),(31,31,31)]'
extra='''original_forms=len(forms)
for bits,letter,wideletter in [(8,'b','h'),(16,'h','s'),(32,'s','d')]:
 for high in [False,True]:
  narrow=str((128 if high else 64)//bits)+letter;wide=str(64//bits)+wideletter;suffix='2' if high else ''
  for sign in ['s','u']:
   for name in ['shll','addl','subl','addw','subw','mull','mlal','mlsl','abdl','abal']:
    op=sign+name+suffix;old=name in ['mlal','mlsl','abal']
    for shift in (range(bits) if name=='shll' else [0]):
     asm=f'{op} v{{d}}.{wide},v{{n}}.{wide if name in ["addw","subw"] else narrow},'
     asm+=f'#{shift}' if name=='shll' else f'v{{m}}.{narrow}'
     add(asm,op.capitalize(),128,bits,shift,binary=name!='shll',old=old)
  for name in ['xtn','shrn','rshrn']:
   op=name+suffix
   for shift in ([0] if name=='xtn' else range(1,bits+1)):
    asm=f'{op} v{{d}}.{narrow},v{{n}}.{wide}'+(f',#{shift}' if shift else '')
    add(asm,op.capitalize(),128 if high else 64,bits,shift,old=high)
'''
s=s.replace(marker,extra+marker).replace('unified_vector41.inc','unified_vector42.inc').replace('UnifiedVector41','UnifiedVector42').replace('generate-vector41.py','generate-vector42.py')
(b/'generate-vector42.py').write_text(s);(b/'start-vector42.py').write_text((b/'start-vector41.py').read_text().replace('41','42'))
