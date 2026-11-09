from pathlib import Path
import subprocess,json,shutil
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')/'pmu-calibration';b.mkdir(exist_ok=True)
c='''extern void branch_loop(int); int main(int argc,char**argv) { branch_loop(argc>1 && argv[1][0]=='1'); return 0; }\n'''
s=''' .text
 .align 4
 .globl branch_loop
 .type branch_loop,@function
branch_loop:
 li.d $t0, 10000000
 bnez $a0, 2f
1:
 addi.d $t0, $t0, -1
 bne $zero, $zero, 3f
3:
 bnez $t0, 1b
 jr $ra
2:
 addi.d $t0, $t0, -1
 beq $zero, $zero, 4f
4:
 bnez $t0, 2b
 jr $ra
 .size branch_loop, .-branch_loop
 .section .note.GNU-stack,"",@progbits
'''
(b/'main.c').write_text(c);(b/'loop.S').write_text(s)
cc=shutil.which('gcc');assert cc,'gcc unavailable'
subprocess.run([cc,'-O2',str(b/'main.c'),str(b/'loop.S'),'-o',str(b/'calibrate')],check=True)
rows=[]
for n in range(3):
 for on in ['0','1']:
  r=subprocess.run(['taskset','-c','2','perf','stat','-x,','-e','cycles:u,instructions:u,branches:u,branch-misses:u','--',str(b/'calibrate'),on],capture_output=True,text=True,check=True)
  rows.append({'trial':n,'extra_branch_taken':on,'raw':r.stderr})
(b.parent/'pmu-branch-calibration.json').write_text(json.dumps({'loops':10000000,'source':c,'assembly':s,'rows':rows},indent=2));print(json.dumps(rows,indent=2))
