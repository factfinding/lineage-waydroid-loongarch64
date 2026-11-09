from pathlib import Path
import subprocess,json,hashlib,shutil,os,time,re
b=Path('/var/lib/waydroid/deploy-backups/20261031-vector-fp-optimization');t=Path('/home/noctis/.local/share/waydroid/data/local/tmp/vector-fp-optimization-20261031');root=Path('/var/lib/waydroid');p=root/'overlay_rw/system/system/lib64/libberberis_arm64.so';candidate=t/'candidate5/libberberis_arm64.so';before=json.loads((b/'before.json').read_text())
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
def get(args):return subprocess.run(a+args,check=True,capture_output=True,text=True,timeout=45).stdout
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
assert (b/'product-build.exit').read_text().strip()=='0'
for n in ['candidate5-targeted','candidate5-full','cross-exec','large-aot','validation','validation-all']:assert (t/(n+'.exit')).read_text().strip()=='0',n
assert (b/'rollback.py').exists()
expected=json.loads((b/'candidate-hashes.json').read_text())['libberberis_arm64.so']
assert sha(candidate)==expected
assert sha(p)==before['library_sha256']
assert get(['settings','get','global','gpu_debug_layers'])==before['layers']
assert get(['settings','get','global','gpu_debug_app'])==before['app']
assert get(['settings','get','global','enable_gpu_debug_layers'])==before['enable']
assert get(['getenforce'])==before['selinux']
assert set(get(['pm','list','packages','-U']).splitlines())==set(before['packages'].splitlines())
props=get(['getprop']);(b/'properties-at-deploy.txt').write_text(props)
for n,h in before['config'].items():assert sha(root/n)==h,n
for n,h in before['overlays'].items():assert sha(root/'overlay_rw'/n)==h,n
hot=json.loads((t/'hotpath-comparison.json').read_text())['summary']
assert all(hot[str(i)]['percent']['instructions']<0 for i in [0,4]),hot
assert all(hot[str(i)]['percent']['cpu_ns']<3 for i in [0,1,2,4]),hot
assert hot['2']['candidate5']['bytes']<hot['2']['baselinebench']['bytes']/2
workloads=json.loads((t/'workloads.json').read_text())
assert all(r['errors']==0 for r in workloads['rows'])
assert max(v['percent'] for v in workloads['summary'].values())<3,workloads['summary']
assert sha(b/'offline-overlays.tar.gz')==json.loads((b/'offline.json').read_text())['archive_sha256']
subprocess.run(['runuser','-u','noctis','--','env','XDG_RUNTIME_DIR=/run/user/1000','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus','waydroid','session','stop'],check=True,timeout=60)
try:
 s=subprocess.run(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-s'],check=True,capture_output=True,text=True).stdout;assert 'STOPPED' in s,s
 tmp=p.with_name(p.name+'.cpu-optimization');assert not tmp.exists();shutil.copy2(p,tmp)
 with tmp.open('wb') as f:f.write(candidate.read_bytes());f.flush();os.fsync(f.fileno())
 os.chown(tmp,0,0);tmp.chmod(0o644);os.replace(tmp,p);os.sync()
 (b/'deployed.json').write_text(json.dumps({'time':time.strftime('%Y-%m-%dT%H:%M:%S%z'),'sha256':sha(p),'old_sha256':before['library_sha256'],'only_library_replaced':True},indent=2))
finally:
 with open('/home/noctis/waydroid-vector-fp-optimization-20261031.log','ab') as log:
  subprocess.Popen(['runuser','-u','noctis','--','env','XDG_RUNTIME_DIR=/run/user/1000','WAYLAND_DISPLAY=wayland-0','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus','waydroid','show-full-ui'],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
print((b/'deployed.json').read_text())
