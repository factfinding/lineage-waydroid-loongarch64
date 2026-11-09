#!/usr/bin/env python3
"""Build exact legal SIMD patterns with GNU/LLVM agreement; no raw guest opcode enters IR."""
from pathlib import Path
import argparse,subprocess,struct,json,hashlib
p=argparse.ArgumentParser();p.add_argument('--work',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--gnu-prefix',required=True);a=p.parse_args();a.work.mkdir(parents=True,exist_ok=True)
forms=[]
def add(asm,op,width,bits,shift=0,binary=False,old=False):
 forms.append((asm,op,width,bits,shift,binary,old))
base_ops={'add':'Add','sub':'Sub','mul':'Mul','mla':'Mla','mls':'Mls','cmeq':'Eq','cmgt':'Gt','cmge':'Ge','cmhi':'Hi','cmhs':'Hs','cmtst':'Test','smax':'Smax','smin':'Smin','umax':'Umax','umin':'Umin'}
unary={'abs':'Abs','neg':'Neg','clz':'Clz','cls':'Cls'}
shift_ops={'shl':'Shl','ushr':'Lsr','sshr':'Asr','urshr':'Rlsr','srshr':'Rasr','usra':'Lsra','ssra':'Asra','ursra':'Rlsra','srsra':'Rasra','sli':'Sli','sri':'Sri'}
for width in [64,128]:
 for bits,letter in [(8,'b'),(16,'h'),(32,'s'),(64,'d')]:
  if width==64 and bits==64:continue
  shape=str(width//bits)+letter
  for name,op in base_ops.items():
   if bits==64 and name not in ['add','sub','cmeq','cmgt','cmge','cmhi','cmhs','cmtst']:continue
   add(f'{name} v{{d}}.{shape},v{{n}}.{shape},v{{m}}.{shape}',op,width,bits,binary=True,old=name in ['mla','mls'])
  for name,op in unary.items():
   if bits==64 and name in ['clz','cls']:continue
   add(f'{name} v{{d}}.{shape},v{{n}}.{shape}',op,width,bits)
  for name,op in [('cmeq','Eqz'),('cmgt','Gtz'),('cmge','Gez'),('cmlt','Ltz'),('cmle','Lez')]:
   add(f'{name} v{{d}}.{shape},v{{n}}.{shape},#0',op,width,bits)
  for name,op in shift_ops.items():
   for shift in (range(bits) if name in ['shl','sli'] else range(1,bits+1)):
    add(f'{name} v{{d}}.{shape},v{{n}}.{shape},#{shift}',op,width,bits,shift,old=name in ['usra','ssra','ursra','srsra','sli','sri'])
  for name in ['zip1','zip2','uzp1','uzp2','trn1','trn2']:
   add(f'{name} v{{d}}.{shape},v{{n}}.{shape},v{{m}}.{shape}',name.capitalize(),width,bits,binary=True)
  for group in [16,32,64]:
   if bits<group:add(f'rev{group} v{{d}}.{shape},v{{n}}.{shape}','Reverse',width,bits,group//8)
 for name,op in [('and','And'),('orr','Or'),('eor','Xor'),('bic','Bic'),('orn','Orn'),('bsl','Bsl'),('bit','Bit'),('bif','Bif')]:
  shape=str(width//8)+'b';add(f'{name} v{{d}}.{shape},v{{n}}.{shape},v{{m}}.{shape}',op,width,8,binary=True,old=name in ['bsl','bit','bif'])
 for name,op in [('not','Not'),('rbit','Rbit'),('cnt','Cnt')]:
  shape=str(width//8)+'b';add(f'{name} v{{d}}.{shape},v{{n}}.{shape}',op,width,8)
 for shift in range(width//8):
  shape=str(width//8)+'b';add(f'ext v{{d}}.{shape},v{{n}}.{shape},v{{m}}.{shape},#{shift}','Ext',width,8,shift,binary=True)
for name in ['add','sub','cmeq','cmgt','cmge','cmhi','cmhs','cmtst']:
 add(f'{name} d{{d}},d{{n}},d{{m}}',base_ops[name],64,64,binary=True)
for name in ['abs','neg']:add(f'{name} d{{d}},d{{n}}',unary[name],64,64)
for name,op in [('cmeq','Eqz'),('cmgt','Gtz'),('cmge','Gez'),('cmlt','Ltz'),('cmle','Lez')]:add(f'{name} d{{d}},d{{n}},#0',op,64,64)
for name,op in shift_ops.items():
 for shift in (range(64) if name in ['shl','sli'] else range(1,65)):
  add(f'{name} d{{d}},d{{n}},#{shift}',op,64,64,shift,old=name in ['usra','ssra','ursra','srsra','sli','sri'])
original_forms=len(forms)
for bits,letter in [(8,'b'),(16,'h'),(32,'s'),(64,'d')]:
 for width in ([bits,64,128] if bits<64 else [64,128]):
  if width==64 and bits==64: # only the scalar D spelling for this shape
   if width!=bits:continue
  if width==bits:
   dst=letter+'{d}';src=letter+'{n}';rhs=letter+'{m}'
  else:
   shape=str(width//bits)+letter;dst='v{d}.'+shape;src='v{n}.'+shape;rhs='v{m}.'+shape
  for name,op in [('sqadd','Sqadd'),('uqadd','Uqadd'),('sqsub','Sqsub'),('uqsub','Uqsub')]:
   add(f'{name} {dst},{src},{rhs}',op,width,bits,binary=True)
  for name,op in [('sqabs','Sqabs'),('sqneg','Sqneg'),('suqadd','Suqadd'),('usqadd','Usqadd')]:
   add(f'{name} {dst},{src}',op,width,bits,old=name in ['suqadd','usqadd'])
original_forms=len(forms)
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
original_forms=len(forms)
for bits,letter in [(8,'b'),(16,'h'),(32,'s'),(64,'d')]:
 for width in [64,128]:
  shape=str(width//bits)+letter
  for name in ['sshl','ushl','srshl','urshl']:
   if bits==64 and width==64:asm=f'{name} d{{d}},d{{n}},d{{m}}'
   else:asm=f'{name} v{{d}}.{shape},v{{n}}.{shape},v{{m}}.{shape}'
   add(asm,name.capitalize(),width,bits,binary=True)
original_forms=len(forms)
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
original_forms=len(forms)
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
original_forms=len(forms)
for bits,letter in [(8,'b'),(16,'h'),(32,'s'),(64,'d')]:
 for width in ([bits,64,128] if bits<64 else [64,128]):
  scalar=width==bits
  dst=letter+'{d}' if scalar else 'v{d}.'+str(width//bits)+letter
  src=letter+'{n}' if scalar else 'v{n}.'+str(width//bits)+letter
  for name in ['sqshl','uqshl','sqshlu']:
   for shift in range(bits):
    add(f'{name} {dst},{src},#{shift}',name.capitalize()+'Immediate',width,bits,shift)
original_forms=len(forms)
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
original_forms=len(forms)
for bits,letter in [(8,'b'),(16,'h'),(32,'s'),(64,'d')]:
 for width in ([bits,64,128] if bits<64 else [64,128]):
  scalar=width==bits
  dst=letter+'{d}' if scalar else 'v{d}.'+str(width//bits)+letter
  src=letter+'{n}' if scalar else 'v{n}.'+str(width//bits)+letter
  rhs=letter+'{m}' if scalar else 'v{m}.'+str(width//bits)+letter
  for name in ['sqshl','uqshl','sqrshl','uqrshl']:
   add(f'{name} {dst},{src},{rhs}',name.capitalize(),width,bits,binary=True)
aliases=[(0,1,2),(1,1,2),(2,1,2),(31,31,31)]
lines=[asm.format(d=d,n=n,m=m) for asm,*rest in forms for d,n,m in aliases]
(a.work/'instructions.s').write_text('.text\n'+'\n'.join(lines)+'\n')
def run(args):return subprocess.run(list(map(str,args)),check=True,capture_output=True).stdout
run([a.gnu_prefix+'as',a.work/'instructions.s','-o',a.work/'gnu.o']);run(['llvm-mc-20','--triple=aarch64','--filetype=obj',a.work/'instructions.s','-o',a.work/'llvm.o'])
for name in ['gnu','llvm']:run(['llvm-objcopy-20','--only-section=.text','-O','binary',a.work/(name+'.o'),a.work/(name+'.bin')])
raw=(a.work/'gnu.bin').read_bytes();assert raw==(a.work/'llvm.bin').read_bytes();codes=struct.unpack('<'+'I'*(len(raw)//4),raw)
groups={False:[],True:[]};ops={}
for i,(asm,op,width,bits,shift,binary,old) in enumerate(forms):
 mask=0xffe0fc00 if binary else 0xfffffc00;key=codes[i*4]&mask
 groups[binary].append((key,op,width,bits,shift));ops[op]=(binary,old)
 assert all((codes[i*4+j]&mask)==key for j in range(4))
for group in groups.values():assert len({r[0] for r in group})==len(group)
# Other pattern masks must not reinterpret any legal emitted instruction.
for i,(asm,op,width,bits,shift,binary,old) in enumerate(forms):
 for m,group in [(0xfffffc00,groups[False]),(0xffe0fc00,groups[True])]:
  table={r[0]:r[1:] for r in group}
  for word in codes[i*4:i*4+4]:
   if (word&m) in table:assert table[word&m]==(op,width,bits,shift),(asm,hex(word),table[word&m])
a.output.mkdir(parents=True,exist_ok=True)
decode='// Generated by generate-vector46.py; GNU/LLVM agree. Exact legal forms only.\n'
for name,group in [('Unary',groups[False]),('Binary',groups[True])]:
 decode+='constexpr VectorPattern kVector'+name+'Patterns[]{\n'+''.join('{'+hex(key)+',VectorOperation::k'+op+','+','.join(map(str,[width,bits,shift]))+'},\n' for key,op,width,bits,shift in sorted(group))+'};\n'
(a.output/'vector_decode.inc').write_text(decode)
fixture='// Generated by generate-vector46.py; independent GNU/LLVM assembly.\nstruct UnifiedVector38Case {const char* name;uint32_t words[4];};\nconstexpr UnifiedVector38Case kUnifiedVector38Cases[]{\n'
fixture+=''.join('{'+json.dumps(form[0])+',{'+','.join(hex(v) for v in codes[i*4:i*4+4])+'}},\n' for i,form in enumerate(forms))+'};\n';(a.output/'unified_vector38.inc').write_text(fixture)
(a.output/'operations.json').write_text(json.dumps(ops,indent=2)+'\n')
newfixture='// Generated by generate-vector46.py; GNU/LLVM agree.\nstruct UnifiedVector46Case {const char* name;uint32_t words[4];};\nconstexpr UnifiedVector46Case kUnifiedVector46Cases[]{\n'+''.join('{'+json.dumps(form[0])+',{'+','.join(hex(v) for v in codes[i*4:i*4+4])+'}},\n' for i,form in enumerate(forms) if i>=original_forms)+'};\n'
(a.output/'unified_vector46.inc').write_text(newfixture)
report={'new_forms':len(forms)-original_forms,'forms':len(forms),'encodings':len(codes),'operations':len(ops),'sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in a.output.iterdir() if p.is_file()},'gnu':run([a.gnu_prefix+'as','--version']).decode().splitlines()[0],'llvm':run(['llvm-mc-20','--version']).decode().splitlines()[0]};(a.work/'report.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
