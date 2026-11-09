from pathlib import Path
import json,hashlib,subprocess
b=Path(__file__).resolve().parent
manifest={};patch=[]
for n in json.loads((b/'files.json').read_text()):
 old=b/'baseline-source'/n;new=b/'source'/n
 a=old.read_bytes() if old.exists() else None;z=new.read_bytes()
 manifest[n]={'before':hashlib.sha256(a).hexdigest() if a is not None else None,'after':hashlib.sha256(z).hexdigest()}
 r=subprocess.run(['diff','-u','--label','a/'+n if a is not None else '/dev/null','--label','b/'+n,str(old) if old.exists() else '/dev/null',str(new)],capture_output=True,check=False)
 assert r.returncode in [0,1],r.stderr
 patch.append(r.stdout)
(b/'implementation.patch').write_bytes(b''.join(patch))
(b/'manifest.json').write_text(json.dumps(manifest,indent=2)+'\n')
print('Packaged',len(manifest),'scoped files')
