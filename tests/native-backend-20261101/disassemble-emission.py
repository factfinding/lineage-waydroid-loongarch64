from remote import *
import re,json
name=sys.argv[1];assert name.isalnum()
rows=[]
for line in (BASE/('evidence/emission-'+name+'.log')).read_text().splitlines():
 m=re.fullmatch(r'NATIVE_DUMP name=(\w+) native=([01]) guest=(\d+) hex=([0-9a-f]+)',line)
 if m:rows.append((m[1]+'-'+m[2],m[4]))
assert rows
script='''from pathlib import Path
import subprocess,json
b=Path(LOG)/('emission-'+TAG);b.mkdir(exist_ok=True)
bin=Path(ROOT)/'prebuilts/clang/host/linux-x86/clang-r563880c/bin';out={}
for name,hexdata in ROWS:
 raw=bytes.fromhex(hexdata);src='.text\\n.globl entry\\nentry:\\n.byte '+','.join(str(c) for c in raw)+'\\n'
 p=b/(name+'.o')
 subprocess.run([str(bin/'llvm-mc'),'--triple=loongarch64','--filetype=obj','-o',str(p)],input=src.encode(),check=True)
 out[name]=subprocess.check_output([str(bin/'llvm-objdump'),'-d','--mattr=+lsx,+lbt',str(p)],text=True)
print(json.dumps(out))
'''.replace('ROOT',repr(ROOT)).replace('LOG',repr(LOG)).replace('TAG',repr(name)).replace('ROWS',repr(rows))
result=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
for key,value in result.items():(BASE/('evidence/emission-'+name+'-'+key+'.txt')).write_text(value)
print('Disassembled',len(result),'native/legacy emission samples')
