from pathlib import Path
import json,subprocess,sys,base64
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native-backend-20261101'))
from remote import SSH
tag=sys.argv[1];assert tag.isalnum()
s="""from pathlib import Path
import json,base64
b=Path('/home/noctis/backend-performance-20261103');t=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101');out={}
for p in b.glob(TAG+'*'):
 if p.is_file():out[p.name]=base64.b64encode(p.read_bytes()).decode()
for pattern in [TAG+'-*.xml','cross-exec-'+TAG+'.*','large-aot-'+TAG+'.*']:
 for p in t.glob(pattern):
  if p.is_file():out[p.name]=base64.b64encode(p.read_bytes()).decode()
print(json.dumps(out))
""".replace('TAG',repr(tag))
d=json.loads(subprocess.check_output(SSH+['ssh la64-root python3 -'],input=s.encode()));b=Path(__file__).resolve().parent/'evidence'/'validation';b.mkdir(exist_ok=True)
for n,v in d.items():(b/n).write_bytes(base64.b64decode(v))
print('Collected',len(d),'validation artifacts')
