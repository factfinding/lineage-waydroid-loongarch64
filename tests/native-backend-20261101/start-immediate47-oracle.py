from remote import *
import base64
s=(BASE/'generate-immediate47-oracle.py').read_bytes()
run('''from pathlib import Path
import subprocess,os,base64
b=Path(LOG)/'immediate47-oracle';b.mkdir(exist_ok=True)
(b/'generate.py').write_bytes(base64.b64decode(DATA))
env=os.environ.copy();env['LD_LIBRARY_PATH']=LOG+'/oracle-tools/root/usr/lib/x86_64-linux-gnu'
args=['python3',str(b/'generate.py'),'--work',str(b/'work'),'--input',LOG+'/immediate47/work','--output',str(b/'unified_immediate47_oracle.inc'),'--gnu-prefix',LOG+'/oracle-tools/root/usr/bin/aarch64-linux-gnu-','--qemu',LOG+'/oracle-tools/root/usr/bin/qemu-aarch64']
with (b/'generate.log').open('wb') as f:p=subprocess.Popen(args,stdout=f,stderr=subprocess.STDOUT,env=env,start_new_session=True)
print(p.pid)
'''.replace('LOG',repr(LOG)).replace('DATA',repr(base64.b64encode(s).decode())))
