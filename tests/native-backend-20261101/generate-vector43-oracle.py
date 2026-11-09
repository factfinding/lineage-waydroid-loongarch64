from pathlib import Path
import argparse,subprocess,struct,json,hashlib
p=argparse.ArgumentParser();p.add_argument('--work',type=Path,required=True);p.add_argument('--input',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--gnu-prefix',required=True);p.add_argument('--qemu',required=True);a=p.parse_args();a.work.mkdir(parents=True,exist_ok=True)
def run(args):
 r=subprocess.run(list(map(str,args)),capture_output=True)
 if r.returncode:print(r.stderr.decode());r.check_returncode()
 return r.stdout
# Input was checked byte-for-byte by GNU and LLVM in vector39 generator.
raw=(a.input/'gnu.bin').read_bytes();assert raw==(a.input/'llvm.bin').read_bytes();allwords=struct.unpack('<'+'I'*(len(raw)//4),raw);words=allwords[-4140:]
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
s+='static unsigned words[]={'+','.join(hex(w) for w in words)+'};\n'
s+='static U edges[]={'+','.join(hex(v)+'ULL' for v in edges)+'};\nstatic U hashes[4140];\n'
s+=r'''
void* memset(void* p,int c,U n){unsigned char* b=p;for(U i=0;i<n;++i)b[i]=c;return p;}
U next(U* x){*x^=*x<<13;*x^=*x>>7;return *x^=*x<<17;}
void _start(void){
 for(unsigned i=0;i<4140;++i){U h=14695981039346656037ULL,random=0x39193919;
  for(unsigned trial=0;trial<256;++trial){U src[64],out[65];
   for(unsigned j=0;j<64;++j)src[j]=next(&random);
   if(trial<128){
    unsigned word=words[i],bits,shift=0;
    if((word&0x0f000000)==0x0f000000){unsigned immh=(word>>19)&15;bits=8;while(immh>>=1)bits*=2;shift=2*bits-((word>>16)&127);}
    else bits=8u<<((word>>22)&3);
    U mask=bits==32?~0ULL:(1ULL<<(bits*2))-1,half=shift?1ULL<<(shift-1):1;
    U signedmax=(1ULL<<(bits-1))-1,unsignedmax=(1ULL<<bits)-1;
    U centers[]={0,1,mask,signedmax<<shift,(-(1ULL<<(bits-1)))<<shift,unsignedmax<<shift,
      (unsignedmax+1)<<shift,(1ULL<<(bits*2-1))-1,1ULL<<(bits*2-1),half,(signedmax<<shift)+half,(unsignedmax<<shift)+half};
    for(unsigned r=0;r<32;++r){src[r*2]=src[r*2+1]=0;
      for(unsigned lane=0;lane<128/(bits*2);++lane){unsigned bit=lane*bits*2;
        U v=(centers[(trial+r*7+lane*3)%12]+(U)((int)(trial/12)%3-1))&mask;
        src[r*2+bit/64]|=v<<(bit%64);
      }
    }
   }
   run_one(src,out,fn[i],0x12ULL|((U)(trial&1)<<27));
   for(unsigned j=0;j<65;++j)h=(h^out[j])*1099511628211ULL;
  }hashes[i]=h;
 }
 register U x0 __asm__("x0")=1,x1 __asm__("x1")=(U)hashes,x2 __asm__("x2")=sizeof(hashes),x8 __asm__("x8")=64;
 __asm__ volatile("svc #0" : "+r"(x0) : "r"(x1),"r"(x2),"r"(x8) : "memory");
 x0=0;x8=93;__asm__ volatile("svc #0" : : "r"(x0),"r"(x8) : "memory");__builtin_unreachable();
}
'''
(a.work/'runner.c').write_text(s)
run(['clang','--target=aarch64-linux-gnu','-O2','-mgeneral-regs-only','-ffreestanding','-fno-builtin','-fno-stack-protector','-c',a.work/'runner.c','-o',a.work/'runner-c.o'])
run([a.gnu_prefix+'as',a.work/'runner.s','-o',a.work/'runner-s.o']);run([a.gnu_prefix+'ld','-static','-e','_start',a.work/'runner-c.o',a.work/'runner-s.o','-o',a.work/'oracle'])
out=run([a.qemu,'-cpu','max',a.work/'oracle']);assert len(out)==4140*8;(a.work/'oracle.bin').write_bytes(out);hashes=struct.unpack('<4140Q',out)
text='// Independent GNU/LLVM instruction encoding + QEMU ARM execution.\nconstexpr uint64_t kVector43Edges[]={'+','.join(hex(v)+'ULL' for v in edges)+'};\nconstexpr uint64_t kVector43Hashes[]={'+','.join(hex(v)+'ULL' for v in hashes[:4140])+'};\n';a.output.write_text(text)
report={'encodings':4140,'trials':256,'native_oracle_executions':4140*256,'sha256':hashlib.sha256(a.output.read_bytes()).hexdigest(),'qemu':run([a.qemu,'--version']).decode().splitlines()[0]};(a.work/'report.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
