from pathlib import Path
import hashlib,json,subprocess,sys

b=Path(__file__).resolve().parent
sys.path.insert(0,str(b.parent/'native-backend-20261101'))
from remote import SSH

script=r'''
from pathlib import Path
import subprocess,json,hashlib,datetime
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
def call(args):
 r=subprocess.run(a+args,capture_output=True,text=True,timeout=20)
 assert r.returncode==0,(args,r.stderr)
 return r.stdout
root=Path('/var/lib/waydroid')
before=json.loads((root/'deploy-backups/20261103-cache-index/before.json').read_text())
expected='6091811c63780f8d21c666826a4803b7b9b9032aa77562cbe88e2a36ce72afdb'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert call(['sha256sum','/system/lib64/libberberis_arm64.so']).split()[0]==expected
assert call(['getprop','berberis.unified_native']).strip()=='1'
assert call(['getprop','berberis.profiling']).strip()==''
for k,v in before['config'].items():assert sha(root/k)==v,k
for k,v in before['overlays'].items():assert sha(root/'overlay_rw'/k)==(expected if k=='system/system/lib64/libberberis_arm64.so' else v),k
for k,v in before['gpu'].items():assert call(['settings','get','global',k])==v,k
assert call(['getenforce'])==before['selinux']
assert set(call(['pm','list','packages','-U']).splitlines())==set(before['packages'].splitlines())
pid=call(['pidof','com.miHoYo.ys.bilibili']).strip()
assert pid.isdigit()
assert 'libberberis_arm64.so' in call(['cat','/proc/'+pid+'/maps'])
crash=call(['logcat','-b','crash','-d','-v','threadtime'])
out={'time':datetime.datetime.now().astimezone().isoformat(),'pid':pid,'runtime_sha256':expected,'global_native':'1','profiling':'','configs_unchanged':True,'other_overlays_unchanged':True,'gpu_settings_unchanged':True,'packages_unchanged':True,'selinux_unchanged':True,'runtime_mapped':True,'crash_buffer':crash}
print(json.dumps(out))
'''
r=subprocess.run(SSH+['ssh la64-root python3 -'],input=script.encode(),capture_output=True,timeout=120)
assert r.returncode==0,r.stderr.decode()
d=json.loads(r.stdout)
(b/'evidence/final-check.json').write_text(json.dumps(d,indent=2))
print(json.dumps(d,indent=2))
