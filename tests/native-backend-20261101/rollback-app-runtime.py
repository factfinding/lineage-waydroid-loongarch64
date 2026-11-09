from pathlib import Path
import json,hashlib,shutil,os,subprocess
b=Path('/var/lib/waydroid/deploy-backups/20261102-unified-native');root=Path('/var/lib/waydroid');p=root/'overlay_rw/system/system/lib64/libberberis_arm64.so'
state=subprocess.check_output(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-s'],text=True)
assert 'STOPPED' in state,'Stop the Waydroid session before replacing its mapped runtime'
before=json.loads((b/'before.json').read_text());old=b/'libberberis_arm64.so.before';sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert sha(old)==before['library_sha256'];allowed={before['library_sha256']}
for f in b.glob('candidate-*-hashes.json'):allowed.add(json.loads(f.read_text())['libberberis_arm64.so'])
assert sha(p) in allowed,'Unexpected external runtime change'
global_config=b/'global-config.json'
if global_config.exists():
 after=json.loads(global_config.read_text())['sha256']
 for name,h in before['config'].items():
  current=root/name
  assert sha(current) in {h,after[name]},'Unexpected external config change: '+name
  backup=b/(name+'.before');assert sha(backup)==h
  temp=current.with_name(current.name+'.unified-rollback');assert not temp.exists()
  shutil.copy2(backup,temp);os.chown(temp,0,0);os.replace(temp,current)
tmp=p.with_name(p.name+'.unified-rollback');assert not tmp.exists();shutil.copy2(old,tmp);os.chown(tmp,0,0);os.replace(tmp,p);os.sync()
print('Original runtime restored. Restart Waydroid and restore saved runtime properties.')
