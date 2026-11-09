from pathlib import Path
import json,tempfile,hashlib,shutil,subprocess
b=Path(__file__).resolve().parent
manifest=json.loads((b/'native24-manifest.json').read_text())
with tempfile.TemporaryDirectory(prefix='native24-patch-') as d:
 root=Path(d)
 for n in manifest:
  old=b/'baseline-source'/n
  if old.exists():
   p=root/n;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(old,p)
 r=subprocess.run(['patch','-p1','-i',str(b/'native24-implementation.patch')],cwd=d,capture_output=True,text=True,check=True)
 for n,m in manifest.items():assert hashlib.sha256((root/n).read_bytes()).hexdigest()==m['after'],n
 (b/'evidence/patch-replay-native24.json').write_text(json.dumps({'files_matched':len(manifest),'output':r.stdout},indent=2))
print('All',len(manifest),'scoped files reproduce from baseline + patch')
