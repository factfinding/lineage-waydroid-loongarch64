from remote import *
import json,base64
script='''from pathlib import Path
import hashlib,json,base64
b=Path(LOG);out={}
for prefix in ['oracle35','oracle36','memory37']:
 root=b/prefix
 for name in ['instructions.s','runner.s','runner.c','report.json','provenance.json','oracle.bin']:
  p=root/'work'/name
  if p.exists():out[prefix+'-'+name]=base64.b64encode(p.read_bytes()).decode()
 for name in ['generate.log','generate-retry.log']:
  p=root/name
  if p.exists():out[prefix+'-'+name]=base64.b64encode(p.read_bytes()).decode()
packages={p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in (b/'oracle-tools').glob('*.deb')}
out['oracle-tools-packages.json']=base64.b64encode(json.dumps({'private_prefix':str(b/'oracle-tools/root'),'packages':packages,'system_install':False},indent=2).encode()).decode()
print(json.dumps(out))
'''.replace('LOG',repr(LOG))
data=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
for n,v in data.items():(BASE/'evidence'/n).write_bytes(base64.b64decode(v))
print('Saved',len(data),'oracle input/output/tool provenance artifacts')
