from remote import *
import json
script='''from pathlib import Path
import subprocess,json
b=Path(LOG);p=b/'workloads-arm64'
p.write_bytes(subprocess.check_output(['ssh','la64-root','cat /home/noctis/.local/share/waydroid/data/local/tmp/berberis-workloads-1792911502308219170/workloads-arm64']))
out={}
objdump=sorted(Path('/home/noctis/aosp-la64/lineage-waydroid-23.2/prebuilts/clang/host/linux-x86').glob('clang-*/bin/llvm-objdump'))[-1]
for name in ['float_dot','hash_bytes','decimal_parse','pointer_chase','atomic_update','indirect_calls']:
 out[name]=subprocess.check_output([str(objdump),'-d','--disassemble-symbols='+name,str(p)],text=True)
print(json.dumps(out))
'''.replace('LOG',repr(LOG))
out=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
for n,s in out.items():(BASE/'evidence'/('workload-'+n+'-arm.txt')).write_text(s)
print(out['float_dot']);print(out['hash_bytes']);print(out['atomic_update'])
