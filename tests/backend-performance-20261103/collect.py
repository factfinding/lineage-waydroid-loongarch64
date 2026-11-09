from pathlib import Path
import subprocess,json,sys,base64
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native-backend-20261101'));from remote import SSH
b=Path(__file__).resolve().parent;tag=sys.argv[1];assert tag.isalnum()
s=r'''from pathlib import Path
import base64,json
b=Path('/home/noctis/backend-performance-20261103')/TAG
print(json.dumps({p.name:base64.b64encode(p.read_bytes()).decode() for p in b.iterdir() if p.is_file() and p.suffix in ['.txt','.json','.log'] and p.stat().st_size<20*1024*1024}))
'''.replace('TAG',repr(tag))
r=json.loads(subprocess.check_output(SSH+['ssh la64-root python3 -'],input=s.encode()));out=b/'evidence'/tag;out.mkdir(exist_ok=True)
for n,v in r.items():(out/n).write_bytes(base64.b64decode(v))
print('Collected',len(r),'artifacts',tag)
