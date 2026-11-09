from pathlib import Path
import tarfile,json,hashlib,subprocess,sys
b=Path(__file__).resolve().parent
sys.path.insert(0,str(b.parent/'native-backend-20261101'))
from remote import SSH,LOG
files=[p for p in b.rglob('*') if p.is_file() and '__pycache__' not in p.parts and not p.name.endswith('.tar.gz') and p.name!='persisted.json']
expected={str(p.relative_to(b)):hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
package=b/'handoff.tar.gz'
with tarfile.open(package,'w:gz') as t:
 for p in files:t.add(p,arcname=str(p.relative_to(b)),recursive=False)
remote=LOG+'/backend-performance-20261103.tar.gz'
subprocess.run(['scp','-q','-o','ControlPath=/tmp/codex-astc-check.sock',str(package),'noctis@192.168.5.22:'+remote],check=True)
section='## 2026-11-03 native83b：缓存读取优化（当前状态）\n\n'+(b/'STATUS.txt').read_text()+'\n\n'
script='''from pathlib import Path
import tarfile,hashlib,json
root=Path('/home/noctis/aosp-la64/lineage-waydroid-loongarch64');b=root/'tests/backend-performance-20261103';p=Path(REMOTE)
assert hashlib.sha256(p.read_bytes()).hexdigest()==DIGEST
with tarfile.open(p) as t:
 assert all(m.isfile() and m.name in EXPECTED for m in t.getmembers())
 t.extractall(b,filter='data')
for n,h in EXPECTED.items():assert hashlib.sha256((b/n).read_bytes()).hexdigest()==h,n
for p in [Path('/home/noctis/aosp-la64/DEVICE.md'),root/'docs/WORKSPACE_HANDOFF.md',root/'docs/RUNTIME_STATUS.md']:
 s=p.read_text();heading=SECTION.splitlines()[0]
 if heading in s:
  start=s.index(heading);end=s.find('\\n## ',start+len(heading));s=s[:start]+(s[end+1:] if end>=0 else '')
 title,_,rest=s.partition('\\n');p.write_text(title+'\\n\\n'+SECTION+rest.lstrip('\\n'))
print(json.dumps({'files':len(EXPECTED),'directory':str(b),'archive_sha256':DIGEST}))
'''.replace('REMOTE',repr(remote)).replace('DIGEST',repr(hashlib.sha256(package.read_bytes()).hexdigest())).replace('EXPECTED',repr(expected)).replace('SECTION',repr(section))
r=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()));(b/'evidence/persisted.json').write_text(json.dumps(r,indent=2));print(json.dumps(r))
