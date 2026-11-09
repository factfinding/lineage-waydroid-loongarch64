#!/usr/bin/env python3
"""Independent ARM oracle for every half bit pattern, including AHP and NaNs."""
import argparse,json,struct,subprocess
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--work',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args();a.work.mkdir(parents=True,exist_ok=True)
def run(args):return subprocess.check_output(list(map(str,args)))
assembly='''.text
.global one
one:
msr fpcr,x2
msr fpsr,xzr
ldr d1,[x0]
fcvtl v0.4s,v1.4h
str q0,[x1]
mrs x3,fpsr
str x3,[x1,#16]
ret
'''
(a.work/'runner.s').write_text(assembly)
run(['aarch64-linux-gnu-as',a.work/'runner.s','-o',a.work/'gnu.o'])
run(['llvm-mc-20','--triple=aarch64','--filetype=obj',a.work/'runner.s','-o',a.work/'llvm.o'])
for name in ['gnu','llvm']:run(['llvm-objcopy-20','--only-section=.text','-O','binary',a.work/(name+'.o'),a.work/(name+'.bin')])
assert (a.work/'gnu.bin').read_bytes()==(a.work/'llvm.bin').read_bytes()
src='''typedef unsigned long long U; extern void one(U*,U*,U); static U hashes[16];
void _start(void){
for(unsigned control=0;control<16;++control){
 U hash=14695981039346656037ULL;
 U fpcr=((U)(control&7)<<24)|((U)(control>>3)<<19);
 for(U h=0;h<65536;h+=4){
  U input=h|((h+1)<<16)|((h+2)<<32)|((h+3)<<48),out[3];one(&input,out,fpcr);
  for(unsigned i=0;i<3;++i)hash=(hash^out[i])*1099511628211ULL;
 }
 hashes[control]=hash;
}
register U x0 __asm__("x0")=1,x1 __asm__("x1")=(U)hashes,x2 __asm__("x2")=sizeof(hashes),x8 __asm__("x8")=64;
__asm__ volatile("svc #0" : "+r"(x0) : "r"(x1),"r"(x2),"r"(x8) : "memory");x0=0;x8=93;
__asm__ volatile("svc #0" : : "r"(x0),"r"(x8) : "memory");__builtin_unreachable();}
'''
(a.work/'runner.c').write_text(src);run(['clang','--target=aarch64-linux-gnu','-O2','-ffreestanding','-fno-builtin','-fno-stack-protector','-c',a.work/'runner.c','-o',a.work/'runner.o']);run(['aarch64-linux-gnu-ld','-static','-e','_start',a.work/'runner.o',a.work/'gnu.o','-o',a.work/'oracle'])
out=run(['qemu-aarch64','-cpu','max',a.work/'oracle']);assert len(out)==128;(a.work/'oracle.bin').write_bytes(out)
a.output.write_text('// GNU/LLVM + QEMU, all 65,536 FP16 patterns, 16 FPCR combinations.\nconstexpr uint64_t kAntutuHalfExhaustive[] = {'+','.join(hex(x)+'ULL' for x in struct.unpack('<16Q',out))+'};\n')
print(json.dumps(dict(executions=16*65536//4,half_patterns=65536,controls=16)))
