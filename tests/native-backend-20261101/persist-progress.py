from remote import *
import tarfile,json,hashlib,re
tag=sys.argv[1];assert tag.isalnum()
archive=BASE/('continuation-checkpoints55-'+tag+'.tar.gz')
with tarfile.open(archive,'w:gz',compresslevel=6) as t:
 for p in sorted(BASE.glob('checkpoint-native*')):
  match=re.fullmatch(r'checkpoint-native(\d+)[a-z]?',p.name)
  if p.is_dir() and match and int(match[1])>=55:t.add(p,arcname=p.name)
paths=[archive]
paths += [p for p in BASE.iterdir() if p.is_file() and p.suffix in ['.py','.txt','.json','.patch','.cc']]
paths += [p for p in (BASE/'evidence').iterdir() if p.is_file()]
for n in json.loads((BASE/'files.json').read_text()):
 paths.append(BASE/'source'/n)
 p=BASE/'baseline-source'/n
 if p.is_file():paths.append(p)
paths=sorted(set(paths))
expected={str(p.relative_to(BASE)):hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}
package=BASE/(tag+'-progress-handoff.tar.gz')
with tarfile.open(package,'w:gz',compresslevel=6) as t:
 for p in paths:t.add(p,arcname=str(p.relative_to(BASE)),recursive=False)
print('Prepared',len(paths),'files,',package.stat().st_size,'bytes',flush=True)
destination=LOG+'/'+package.name
subprocess.run(['scp','-q','-o','ControlPath=/tmp/codex-astc-check.sock',str(package),'noctis@192.168.5.22:'+destination],check=True)
section='## 2026-11-02 '+tag+'：当前执行状态（以本节为准）\n\n'+(BASE/'STATUS.txt').read_text()+'\n最新用户要求“继续完成剩余所有工作”。此记录取代较早暂停状态；全局启用须通过应用验收；当前是否已安装候选库见上述状态。源码、基线、补丁、manifest、阶段快照和原始成功/失败日志见 tests/native-backend-20261101。以下均为历史记录。\n\n'
script='''from pathlib import Path
import json,hashlib,tarfile
root=Path('/home/noctis/aosp-la64/lineage-waydroid-loongarch64');b=root/'tests/native-backend-20261101'
package=Path(DESTINATION)
assert hashlib.sha256(package.read_bytes()).hexdigest()==PACKAGE_HASH
with tarfile.open(package,'r:gz') as t:
 assert all(m.isfile() and m.name in EXPECTED for m in t.getmembers())
 t.extractall(b,filter='data')
for n,h in EXPECTED.items():assert hashlib.sha256((b/n).read_bytes()).hexdigest()==h,n
for p in [Path('/home/noctis/aosp-la64/DEVICE.md'),root/'docs/WORKSPACE_HANDOFF.md',root/'docs/RUNTIME_STATUS.md']:
 s=p.read_text()
 if SECTION.splitlines()[0] not in s:
  title,sep,rest=s.partition('\\n');p.write_text(title+'\\n\\n'+SECTION+rest.lstrip('\\n'))
print(json.dumps({'saved_files':len(EXPECTED),'checkpoint':TAG,'status':'complete_existing_backend_parity_and_global_switch','maintenance_path':str(b),'package_sha256':PACKAGE_HASH}))
'''.replace('DESTINATION',repr(destination)).replace('PACKAGE_HASH',repr(hashlib.sha256(package.read_bytes()).hexdigest())).replace('EXPECTED',repr(expected)).replace('SECTION',repr(section)).replace('TAG',repr(tag))
result=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
(BASE/('evidence/persisted-'+tag+'.json')).write_text(json.dumps(result,indent=2)+'\n')
print(json.dumps(result),flush=True)
