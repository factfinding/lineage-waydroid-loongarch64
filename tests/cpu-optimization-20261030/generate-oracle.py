from pathlib import Path
import subprocess
p=Path(__file__).parent
words=[0x4f829020,0x0f829020,0x4fc29020,0x6ea2d420,0x6ee2d420,0x4e22cc20,0x4e62cc20]
v32=[0,0x80000000,1,0x7fffff,0x800000,0x800001,0x3f000000,0x3f800000,0xbf800000,0x7f7fffff,0x7f800000,0x7fc00001,0x7f800001]
v64=[0,0x8000000000000000,1,0xfffffffffffff,0x10000000000000,0x10000000000001,0x3fe0000000000000,0x3ff0000000000000,0xbff0000000000000,0x7fefffffffffffff,0x7ff0000000000000,0x7ff8000000000001,0x7ff0000000000001]
s='#include <stdint.h>\n#include <stdio.h>\ntypedef uint64_t Q;\ntypedef __uint128_t V;\n'
fns=[]
for index,w in enumerate(words):
 for alias in range(2):
  for span in range(2):
   f=f'f{index}_{alias}_{span}';fns.append(f)
   asm='msr fpcr, %x[c]\\nmov x9, #2\\nmovk x9, #0x0800, lsl #16\\nmsr fpsr, x9\\nldp q0,q1,[%x[i]]\\nldr q2,[%x[i],#32]\\n'
   asm+=(' .inst '+hex(w|alias)+'\\n')*(3 if span else 1)
   asm+='stp q0,q1,[%x[o]]\\nstr q2,[%x[o],#32]\\nmrs x9,fpsr\\nstr x9,[%x[o],#48]'
   s+=f'static void {f}(V* in,Q c,Q* out){{asm volatile("{asm}"::[i]"r"(in),[c]"r"(c),[o]"r"(out):"x9","v0","v1","v2","memory");}}\n'
s+='static void (*fn[])(V*,Q,Q*)={'+','.join(fns)+'};\n'
s+='static Q vals[2][13]={'+','.join('{'+','.join(hex(x)+'ULL' for x in v)+'}' for v in [v32,v64])+'};\n'
s+='static unsigned words[]={'+','.join(hex(x) for x in words)+'};\n'
s+='''int main(void){
Q saved_cr,saved_sr;asm volatile("mrs %0,fpcr\\nmrs %1,fpsr":"=r"(saved_cr),"=r"(saved_sr));
for(unsigned op=0;op<7;++op)for(unsigned alias=0;alias<2;++alias)for(unsigned span=0;span<2;++span)for(unsigned c=0;c<16;++c){
unsigned width=(words[op]&(1u<<22))?64:32;Q* v=vals[width==64];Q hash=14695981039346656037ULL;
for(unsigned i=0;i<13;++i)for(unsigned j=0;j<13;++j){V in[3]={};Q out[7];
for(unsigned lane=0;lane<128/width;++lane){in[0]|=(V)v[(i+j)%13]<<(lane*width);in[1]|=(V)v[i]<<(lane*width);in[2]|=(V)(lane?v[j]:0)<<(lane*width);}
fn[op*4+alias*2+span](in,((c&3)<<22)|((c>>2)<<24),out);
for(unsigned n=0;n<7;++n)hash=(hash^out[n])*1099511628211ULL;
}
printf("0x%016llxULL,\\n",(unsigned long long)hash);
}
asm volatile("msr fpcr,%0\\nmsr fpsr,%1"::"r"(saved_cr),"r"(saved_sr):"memory");return 0;}
'''
(p/'arm-zero-oracle.c').write_text(s)
subprocess.run(['clang','-O2','-o',str(p/'arm-zero-oracle'),str(p/'arm-zero-oracle.c')],check=True)
r=subprocess.run([str((p/'arm-zero-oracle').resolve())],check=True,capture_output=True,text=True)
assert len(r.stdout.splitlines())==448
(p/'source/runtime/arm64/fp_zero_oracle.inc').write_text('// Generated on native ARM64 by generate-oracle.py. 75,712 executions.\nstatic const uint64_t kFpZeroOracle[] = {\n'+r.stdout+'};\n')
print('Independent native ARM64 oracle: 448 groups / 75712 executions')
