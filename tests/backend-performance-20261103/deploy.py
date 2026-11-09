# Runs on the validation host only after private validation has succeeded.
from pathlib import Path
import subprocess,json,hashlib,shutil,os,time,sys
mode,tag=sys.argv[1:3];assert mode in ['candidate','rollback'] and tag.isalnum()
b=Path('/var/lib/waydroid/deploy-backups/20261103-cache-index')
t=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
e=Path('/home/noctis/backend-performance-20261103')
root=Path('/var/lib/waydroid');relative='system/system/lib64/libberberis_arm64.so';p=root/'overlay_rw'/relative
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
def get(args):return subprocess.check_output(a+args,text=True,timeout=45)
if mode=='candidate':
 for test in ['cache','full','indexbench','hotbench','special']:
  assert (e/(tag+'-'+test+'.exit')).read_text().strip()=='0',test
 candidate=t/tag/'libberberis_arm64.so';expected=json.loads((e/(tag+'-hashes.json')).read_text())['libberberis_arm64.so'];assert sha(candidate)==expected
 assert sha(p)=='ba349e1c127f7fa50492886fc33ad732857a06cf3844557e1c20486ec6281deb'
 b.mkdir(exist_ok=False)
 before={'time':time.time(),'library_sha256':sha(p),'properties':get(['getprop']),'packages':get(['pm','list','packages','-U']),'selinux':get(['getenforce']),'config':{n:sha(root/n) for n in ['waydroid.cfg','waydroid_base.prop']},'overlays':{str(q.relative_to(root/'overlay_rw')):sha(q) for q in (root/'overlay_rw').rglob('*') if q.is_file() and not q.is_symlink()},'gpu':{k:get(['settings','get','global',k]) for k in ['gpu_debug_layers','gpu_debug_app','enable_gpu_debug_layers']}}
 assert get(['getprop','berberis.unified_native']).strip()=='1'
 assert get(['getprop','berberis.profiling']).strip()==''
 shutil.copy2(p,b/'libberberis_arm64.so');(b/'before.json').write_text(json.dumps(before,indent=2));shutil.copy2(__file__,b/'deploy.py')
else:
 before=json.loads((b/'before.json').read_text());candidate=b/'libberberis_arm64.so';expected=before['library_sha256'];assert sha(candidate)==expected
for k,v in before['config'].items():assert sha(root/k)==v,k
for k,v in before['gpu'].items():assert get(['settings','get','global',k])==v,k
subprocess.run(['runuser','-u','noctis','--','env','XDG_RUNTIME_DIR=/run/user/1000','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus','waydroid','session','stop'],check=True,timeout=60)
try:
 state=subprocess.check_output(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-s'],text=True);assert 'STOPPED' in state,state
 tmp=p.with_name(p.name+'.cache-index');assert not tmp.exists();shutil.copy2(p,tmp)
 with tmp.open('wb') as f:f.write(candidate.read_bytes());f.flush();os.fsync(f.fileno())
 os.chown(tmp,0,0);tmp.chmod(0o644);os.replace(tmp,p);os.sync();assert sha(p)==expected
 (b/(mode+'.json')).write_text(json.dumps({'time':time.time(),'candidate':tag,'sha256':sha(p),'old_sha256':before['library_sha256']},indent=2))
finally:
 with (e/'waydroid.log').open('ab') as log:
  subprocess.Popen(['runuser','-u','noctis','--','env','XDG_RUNTIME_DIR=/run/user/1000','WAYLAND_DISPLAY=wayland-0','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus','waydroid','show-full-ui'],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
print((b/(mode+'.json')).read_text())
