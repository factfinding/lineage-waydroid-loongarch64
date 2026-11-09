from pathlib import Path
import argparse,subprocess,struct,json,hashlib
p=argparse.ArgumentParser();p.add_argument('--work',type=Path,required=True);p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--gnu-prefix',required=True);p.add_argument('--qemu',required=True);a=p.parse_args();a.work.mkdir(parents=True,exist_ok=True)
def run(args):
 r=subprocess.run(list(map(str,args)),capture_output=True)
 if r.returncode:print(r.stderr.decode());r.check_returncode()
 return r.stdout
# Input was checked byte-for-byte by GNU and LLVM in vector39 generator.
raw=(a.input/'gnu.bin').read_bytes();assert raw==(a.input/'llvm.bin').read_bytes();allwords=struct.unpack('<'+'I'*(len(raw)//4),raw);words=allwords[-352:]
edges=[0,2**64-1,0x8080808080808080,0x7f7f7f7f7f7f7f7f,0x8000800080008000,0x7fff7fff7fff7fff,0x8000000080000000,0x7fffffff7fffffff,0x8000000000000000,0x7fffffffffffffff,0x0101010101010101,0xfefefefefefefefe,0x0102030405060708,0x8877665544332211,0x0001000200030004,0xfffeffff7fff8000]
f=['.text']
for i,w in enumerate(words):f += [f'.global f{i}',f'f{i}: .inst {hex(w)}','ret']
f += ['.global run_one','run_one:','stp x19,x20,[sp,#-32]!','stp x29,x30,[sp,#16]','mov x19,x1','mov x20,x2','msr fpsr,x3']
for r in range(0,32,2):f += [f'ldp q{r},q{r+1},[x0,#{r*16}]']
f+=['blr x20']
for r in range(0,32,2):f += [f'stp q{r},q{r+1},[x19,#{r*16}]']
f+=['mrs x7,fpsr','str x7,[x19,#512]','ldp x29,x30,[sp,#16]','ldp x19,x20,[sp],#32','ret']
(a.work/'runner.s').write_text('\n'.join(f)+'\n')
s='typedef unsigned long long U;\nextern void run_one(U*,U*,void*,U);\n'+''.join(f'extern void f{i}(void);\n' for i in range(len(words)))+'static void* fn[]={'+','.join(f'f{i}' for i in range(len(words)))+'};\n'
s+='static U edges[]={'+','.join(hex(v)+'ULL' for v in edges)+'};\nstatic U hashes[360];\n'
s+=r'''
void* memset(void* p,int c,U n){unsigned char* b=p;for(U i=0;i<n;++i)b[i]=c;return p;}
U next(U* x){*x^=*x<<13;*x^=*x>>7;return *x^=*x<<17;}
void _start(void){
 for(unsigned i=0;i<352;++i){U h=14695981039346656037ULL,random=0x39193919;
  for(unsigned trial=0;trial<256;++trial){U src[64],out[65];
   for(unsigned j=0;j<64;++j)src[j]=next(&random);
   if(trial<16)for(unsigned r=0;r<32;++r){src[r*2]=edges[(trial+r*7)%16];src[r*2+1]=edges[(trial+r*3+7)%16];}
   run_one(src,out,fn[i],0x12ULL|((U)(trial&1)<<27));
   for(unsigned j=0;j<65;++j)h=(h^out[j])*1099511628211ULL;
  }hashes[i]=h;
 }
 for(unsigned op=0;op<8;++op){U h=14695981039346656037ULL;
  for(unsigned aa=0;aa<256;++aa)for(unsigned base=0;base<256;base+=16)for(unsigned sticky=0;sticky<2;++sticky){
   U src[64]={0},out[65];for(unsigned lane=0;lane<16;++lane){src[2+lane/8]|=(U)aa<<((lane%8)*8);src[4+lane/8]|=(U)(base+lane)<<((lane%8)*8);}
   src[0]=src[4];src[1]=src[5];run_one(src,out,fn[(16+op)*4],0x12ULL|((U)sticky<<27));
   h=(h^out[0])*1099511628211ULL;h=(h^out[1])*1099511628211ULL;h=(h^out[64])*1099511628211ULL;
  }hashes[352+op]=h;
 }
 register U x0 __asm__("x0")=1,x1 __asm__("x1")=(U)hashes,x2 __asm__("x2")=sizeof(hashes),x8 __asm__("x8")=64;
 __asm__ volatile("svc #0" : "+r"(x0) : "r"(x1),"r"(x2),"r"(x8) : "memory");
 x0=0;x8=93;__asm__ volatile("svc #0" : : "r"(x0),"r"(x8) : "memory");__builtin_unreachable();
}
'''
(a.work/'runner.c').write_text(s)
run(['clang','--target=aarch64-linux-gnu','-O2','-mgeneral-regs-only','-ffreestanding','-fno-builtin','-fno-stack-protector','-c',a.work/'runner.c','-o',a.work/'runner-c.o'])
run([a.gnu_prefix+'as',a.work/'runner.s','-o',a.work/'runner-s.o']);run([a.gnu_prefix+'ld','-static','-e','_start',a.work/'runner-c.o',a.work/'runner-s.o','-o',a.work/'oracle'])
out=run([a.qemu,'-cpu','max',a.work/'oracle']);assert len(out)==360*8;(a.work/'oracle.bin').write_bytes(out);hashes=struct.unpack('<360Q',out)
text='// Independent GNU/LLVM instruction encoding + QEMU ARM execution.\nconstexpr uint64_t kVector39Edges[]={'+','.join(hex(v)+'ULL' for v in edges)+'};\nconstexpr uint64_t kVector39Hashes[]={'+','.join(hex(v)+'ULL' for v in hashes[:352])+'};\nconstexpr uint64_t kVector39ExhaustiveHashes[]={'+','.join(hex(v)+'ULL' for v in hashes[352:])+'};\n';a.output.write_text(text)
report={'encodings':352,'trials':256,'native_oracle_executions':352*256+65536,'byte_lane_comparisons':65536*16,'sha256':hashlib.sha256(a.output.read_bytes()).hexdigest(),'qemu':run([a.qemu,'--version']).decode().splitlines()[0]};(a.work/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
