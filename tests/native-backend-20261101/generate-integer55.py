from pathlib import Path
import subprocess,struct,json,os
b=Path('/home/noctis/aosp-la64/logs/native-backend-20261101/integer55');b.mkdir(exist_ok=True)
prefix=str(b.parent/'oracle-tools/root/usr/bin/aarch64-linux-gnu-')
os.environ['LD_LIBRARY_PATH']=str(b.parent/'oracle-tools/root/usr/lib/x86_64-linux-gnu')
def run(args):return subprocess.run(list(map(str,args)),check=True,capture_output=True).stdout
forms=[f'crc32{c}{size} w0,w0,{reg}1' for c in ['', 'c'] for size,reg in [('b','w'),('h','w'),('w','w'),('x','x')]]
forms += [f'shll{high} v0.{arr},v1.{src},#{bits}' for high in ['','2'] for arr,src,bits in [('8h','16b' if high else '8b',8),('4s','8h' if high else '4h',16),('2d','4s' if high else '2s',32)]]
(b/'forms.s').write_text('.text\n.arch armv8-a+crc\n'+'\n'.join(forms)+'\n')
run([prefix+'as',b/'forms.s','-o',b/'gnu.o']);run(['llvm-mc-20','--triple=aarch64','--filetype=obj',b/'forms.s','-o',b/'llvm.o'])
for n in ['gnu','llvm']:run(['llvm-objcopy-20','--only-section=.text','-O','binary',b/(n+'.o'),b/(n+'.bin')])
raw=(b/'gnu.bin').read_bytes();assert raw==(b/'llvm.bin').read_bytes();words=struct.unpack('<14I',raw)
hostforms=[f'{op}.w.{sz}.w $a0,$a1,$a2' for op in ['crc','crcc'] for sz in ['b','h','w','d']]
(b/'host.s').write_text('.text\n'+'\n'.join(hostforms)+'\n')
run(['llvm-mc-20','--triple=loongarch64','--filetype=obj',b/'host.s','-o',b/'host.o'])
run(['llvm-objcopy-20','--only-section=.text','-O','binary',b/'host.o',b/'host.bin'])
host=struct.unpack('<8I',(b/'host.bin').read_bytes())
assert list(host)==[(0x240000+poly*0x20000+size*0x8000)|4|(5<<5)|(6<<10) for poly in range(2) for size in range(4)]
asm='.text\n'+''.join(f'.global f{i}\nf{i}: .inst {w:#x}\nret\n' for i,w in enumerate(words[:8]))
(b/'runner.s').write_text(asm)
c='typedef unsigned long long U;\n'+''.join(f'extern U f{i}(U,U);\n' for i in range(8))+'static U (*fn[])(U,U)={'+','.join(f'f{i}' for i in range(8))+'};\n'
c+=r'''
static U output[8*1024*3];
U next(U* x){*x^=*x<<13;*x^=*x>>7;return *x^=*x<<17;}
void _start(void){
 for(unsigned i=0;i<8;++i){U random=0x39193919;
  for(unsigned t=0;t<1024;++t){
   U crc=next(&random),data=next(&random);
   if(t<64){crc=1ULL<<t;data=~crc;}
   if(t==64)crc=data=0;
   if(t==65)crc=data=~0ULL;
   unsigned p=(i*1024+t)*3;output[p]=crc;output[p+1]=data;output[p+2]=fn[i](crc,data);
  }
 }
 register U x0 __asm__("x0")=1,x1 __asm__("x1")=(U)output,x2 __asm__("x2")=sizeof(output),x8 __asm__("x8")=64;
 __asm__ volatile("svc #0":"+r"(x0):"r"(x1),"r"(x2),"r"(x8):"memory");
 x0=0;x8=93;__asm__ volatile("svc #0"::"r"(x0),"r"(x8):"memory");__builtin_unreachable();
}
'''
(b/'runner.c').write_text(c)
run(['clang','--target=aarch64-linux-gnu','-O2','-mgeneral-regs-only','-ffreestanding','-fno-builtin','-fno-stack-protector','-c',b/'runner.c','-o',b/'runner-c.o'])
run([prefix+'as',b/'runner.s','-o',b/'runner-s.o']);run([prefix+'ld','-static','-e','_start',b/'runner-c.o',b/'runner-s.o','-o',b/'oracle'])
qemu=str(b.parent/'oracle-tools/root/usr/bin/qemu-aarch64')
if not Path(qemu).exists():qemu='qemu-aarch64'
raw=run([qemu,'-cpu','max',b/'oracle']);assert len(raw)==8*1024*3*8
values=struct.unpack('<'+'Q'*(len(raw)//8),raw)
text='// GNU/LLVM matched ARM encoding; QEMU independently executed results.\nconstexpr uint32_t kInteger55Codes[]={'+','.join(hex(w) for w in words)+'};\nconstexpr uint64_t kCrc55Oracle[][3]={\n'
text+=''.join('{'+','.join(hex(x)+'ULL' for x in values[i:i+3])+'},\n' for i in range(0,len(values),3))+'};\n'
(b/'unified_integer55.inc').write_text(text)
(b/'report.json').write_text(json.dumps({'crc_forms':8,'crc_reference_cases':8192,'shll_forms':6,'host_crc_encodings':list(host),'gnu_llvm_agree':True,'qemu':run([qemu,'--version']).decode().splitlines()[0]},indent=2))
print((b/'report.json').read_text())
