from pathlib import Path
import subprocess,json,base64,sys
b=Path(__file__).resolve().parent
sys.path.insert(0,str(b.parent/'native-backend-20261101'))
from remote import SSH,LOG
script='''from pathlib import Path
import json,base64,subprocess,shutil
b=Path(LOG);out={}
for tag in ['native84a','native84b','native84base','native84c','native84d']:
 for n in ['build-'+tag+'.log','build-'+tag+'.exit',tag+'-hashes.json']:
  p=b/n
  if p.exists():out[n]=base64.b64encode(p.read_bytes()).decode()
p=b/'native84d-hashes.json'
subprocess.run(['scp','-q',str(p),'la64-root:/home/noctis/backend-optimize-20261103/native84d-hashes.json'],check=True)
print(json.dumps(out))
'''.replace('LOG',repr(LOG))
d=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
p=b/'evidence/build';p.mkdir(exist_ok=True)
for n,v in d.items():(p/n).write_bytes(base64.b64decode(v))
print('Collected',len(d),'build artifacts')
