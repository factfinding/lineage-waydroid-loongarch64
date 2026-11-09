from pathlib import Path
import json,base64,subprocess,sys
b=Path(__file__).resolve().parent
sys.path.insert(0,str(b.parent/'native-backend-20261101'))
from remote import SSH
s='''from pathlib import Path
import json,base64
b=Path('/home/noctis/backend-optimize-20261103');out={}
for n in ['deployment.log','postdeploy.log','postdeploy.json','postdeploy.exit','applications.json','syscalls-after.txt','syscalls-after.json']:
 p=b/n
 if p.exists():out[n]=base64.b64encode(p.read_bytes()).decode()
for n in ['before.json','candidate.json']:
 p=Path('/var/lib/waydroid/deploy-backups/20261103-hotpaths')/n
 if p.exists():out['deployment-'+n]=base64.b64encode(p.read_bytes()).decode()
print(json.dumps(out))
'''
d=json.loads(subprocess.check_output(SSH+['ssh la64-root python3 -'],input=s.encode()))
for n,v in d.items():(b/'evidence'/n).write_bytes(base64.b64decode(v))
print('Collected',len(d),'deployment artifacts')
