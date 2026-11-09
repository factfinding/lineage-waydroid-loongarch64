from pathlib import Path
import argparse,subprocess,struct,json,hashlib
p=argparse.ArgumentParser();p.add_argument('--work',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--gnu-prefix',required=True);a=p.parse_args();a.work.mkdir(parents=True,exist_ok=True);a.output.mkdir(parents=True,exist_ok=True)
def run(args):
 r=subprocess.run(list(map(str,args)),capture_output=True)
 if r.returncode:print(r.stderr.decode());r.check_returncode()
 return r.stdout
lines=[];expected=[]
for cmode in range(15):
 for op in [0,1]:
  for q in [0,1]:
   for imm in range(256):
    for rd in [0,31]:
     if cmode<12:
      wordbits=32 if cmode<8 else 16;letter='s' if wordbits==32 else 'h'
      name=('bic' if op else 'orr') if cmode&1 else ('mvni' if op else 'movi')
      shift=8*(cmode//2 if cmode<8 else (cmode//2)&1)
      asm=f'{name} v{rd}.{(128 if q else 64)//wordbits}{letter},#{imm},lsl #{shift}'
     elif cmode<14:asm=f'{"mvni" if op else "movi"} v{rd}.{4 if q else 2}s,#{imm},msl #{8 if cmode==12 else 16}'
     elif not op:asm=f'movi v{rd}.{16 if q else 8}b,#{imm}'
     else:
      value=sum((255<<(8*i)) for i in range(8) if imm&(1<<i))
      asm=f'movi {"v"+str(rd)+".2d" if q else "d"+str(rd)},#{hex(value)}'
     lines.append(asm);expected.append(0x0f000400|(q<<30)|(op<<29)|((imm>>5)<<16)|(cmode<<12)|((imm&31)<<5)|rd)
(a.work/'instructions.s').write_text('.text\n'+'\n'.join(lines)+'\n');run([a.gnu_prefix+'as',a.work/'instructions.s','-o',a.work/'gnu.o']);run(['llvm-mc-20','--triple=aarch64','--filetype=obj',a.work/'instructions.s','-o',a.work/'llvm.o'])
for name in ['gnu','llvm']:run(['llvm-objcopy-20','--only-section=.text','-O','binary',a.work/(name+'.o'),a.work/(name+'.bin')])
raw=(a.work/'gnu.bin').read_bytes();assert raw==(a.work/'llvm.bin').read_bytes();words=struct.unpack('<'+'I'*(len(raw)//4),raw);assert list(words)==expected
(a.output/'unified_immediate47.inc').write_text('// Independent GNU/LLVM exhaustive integer modified immediate assembly.\nconstexpr uint32_t kUnifiedImmediate47Codes[]={'+','.join(hex(w) for w in words)+'};\n')
r={'encodings':len(words),'cmodes':15,'immediates_per_shape':256,'destination_registers':[0,31],'sha256':hashlib.sha256(raw).hexdigest()};(a.work/'report.json').write_text(json.dumps(r,indent=2));print(json.dumps(r))
