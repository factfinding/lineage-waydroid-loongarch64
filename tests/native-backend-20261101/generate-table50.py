from pathlib import Path
import argparse,subprocess,struct,json,hashlib
p=argparse.ArgumentParser();p.add_argument('--work',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--gnu-prefix',required=True);a=p.parse_args();a.work.mkdir(parents=True,exist_ok=True);a.output.mkdir(parents=True,exist_ok=True)
lines=[]
aliases=[(0,1,2),(1,1,2),(2,1,2),(31,31,31),(0,31,30),(30,31,0),(31,30,0),(1,30,31),(15,15,15),(16,15,16),(0,0,0),(31,0,31)]
for name in ['tbl','tbx']:
 for count in range(1,5):
  for width in [64,128]:
   for d,n,m in aliases:
    table='{'+','.join('v'+str((n+i)%32)+'.16b' for i in range(count))+'}'
    lines.append(f'{name} v{d}.{width//8}b,{table},v{m}.{width//8}b')
(a.work/'instructions.s').write_text('.text\n'+'\n'.join(lines)+'\n')
def run(args):return subprocess.run(list(map(str,args)),check=True,capture_output=True).stdout
run([a.gnu_prefix+'as',a.work/'instructions.s','-o',a.work/'gnu.o']);run(['llvm-mc-20','--triple=aarch64','--filetype=obj',a.work/'instructions.s','-o',a.work/'llvm.o'])
for name in ['gnu','llvm']:run(['llvm-objcopy-20','--only-section=.text','-O','binary',a.work/(name+'.o'),a.work/(name+'.bin')])
raw=(a.work/'gnu.bin').read_bytes();assert raw==(a.work/'llvm.bin').read_bytes();codes=struct.unpack('<'+'I'*(len(raw)//4),raw)
(a.output/'unified_table50.inc').write_text('// Independent GNU/LLVM assembly.\nconstexpr uint32_t kUnifiedTable50Codes[]{'+','.join(hex(v) for v in codes)+'};\n')
report={'encodings':len(codes),'sha256':hashlib.sha256(raw).hexdigest(),'gnu':run([a.gnu_prefix+'as','--version']).decode().splitlines()[0],'llvm':run(['llvm-mc-20','--version']).decode().splitlines()[0]};(a.work/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
