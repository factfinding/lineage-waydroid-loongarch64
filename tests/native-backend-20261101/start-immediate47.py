from remote import *
import base64
s=(BASE/'generate-immediate47.py').read_bytes()
run('''from pathlib import Path
import subprocess,os,base64
b=Path(LOG)/'immediate47';b.mkdir(exist_ok=True)
(b/'generate.py').write_bytes(base64.b64decode(DATA))
env=os.environ.copy();env['LD_LIBRARY_PATH']=LOG+'/oracle-tools/root/usr/lib/x86_64-linux-gnu'
with (b/'generate.log').open('wb') as f:
 p=subprocess.Popen(['python3',str(b/'generate.py'),'--work',str(b/'work'),'--output',str(b/'output'),'--gnu-prefix',LOG+'/oracle-tools/root/usr/bin/aarch64-linux-gnu-'],stdout=f,stderr=subprocess.STDOUT,env=env,start_new_session=True)
print(p.pid)
'''.replace('LOG',repr(LOG)).replace('DATA',repr(base64.b64encode(s).decode())))
