from pathlib import Path
import subprocess,json,hashlib,shutil,os,time
b=Path('/var/lib/waydroid/deploy-backups/20261102-unified-native')
t=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
root=Path('/var/lib/waydroid');p=root/'overlay_rw/system/system/lib64/libberberis_arm64.so'
plan=json.loads((t/'app-acceptance-candidate.json').read_text());tag=plan['candidate'];candidate=t/tag/'libberberis_arm64.so'
before=json.loads((b/'before.json').read_text());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
def get(args):return subprocess.check_output(a+args,text=True,timeout=45)
assert (b/'product-build.exit').read_text().strip()=='0'
for n in [tag+'-full','workloads-'+tag,'native-hotbench-'+tag,'special-'+tag,'applications-baseline']:
 assert (t/(n+'.exit')).read_text().strip()=='0',n
summary=json.loads((t/('summary-'+tag+'.json')).read_text())
assert int(summary['regression']['failures'])==0 and int(summary['regression']['errors'])==0
assert all(v['percent']<3 for v in summary['workloads'].values())
assert all(v['percent']['cpu_ns']<3 for v in summary['hotpaths'].values())
assert (b/'rollback.py').exists()
assert sha(candidate)==plan['sha256']
# Both entry-point executables use the shared runtime, and must match the
# executables used by the standalone service/worker validation.
hashes=json.loads((b/('candidate-'+tag+'-hashes.json')).read_text())
for name in ['berberis_aot','berberis_aot_worker']:
 assert sha(root/'rootfs/system/bin'/name)==hashes[name],name
prior=json.loads((b/'controlled-deployed.json').read_text()) if (b/'controlled-deployed.json').exists() else None
previous_sha=prior['sha256'] if prior else before['library_sha256']
assert sha(p)==previous_sha
assert get(['getprop','berberis.unified_native']).strip() in ['', '0']
assert get(['getprop','berberis.integer_ir']).strip()=='1'
for key,old in [('gpu_debug_layers','layers'),('gpu_debug_app','app'),('enable_gpu_debug_layers','enable')]:assert get(['settings','get','global',key])==before[old]
assert get(['getenforce'])==before['selinux']
assert set(get(['pm','list','packages','-U']).splitlines())==set(before['packages'].splitlines())
for n,h in before['config'].items():assert sha(root/n)==h,n
for n,h in before['overlays'].items():assert sha(root/'overlay_rw'/n)==(previous_sha if n=='system/system/lib64/libberberis_arm64.so' else h),n
(b/'properties-at-deploy.txt').write_text(get(['getprop']))
subprocess.run(['runuser','-u','noctis','--','env','XDG_RUNTIME_DIR=/run/user/1000','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus','waydroid','session','stop'],check=True,timeout=60)
try:
 state=subprocess.check_output(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-s'],text=True);assert 'STOPPED' in state,state
 tmp=p.with_name(p.name+'.unified-candidate');assert not tmp.exists();shutil.copy2(p,tmp)
 with tmp.open('wb') as f:f.write(candidate.read_bytes());f.flush();os.fsync(f.fileno())
 os.chown(tmp,0,0);tmp.chmod(0o644);os.replace(tmp,p);os.sync()
 (b/'controlled-deployed.json').write_text(json.dumps({'time':time.strftime('%Y-%m-%dT%H:%M:%S%z'),'candidate':tag,'sha256':sha(p),'old_sha256':previous_sha,'original_sha256':before['library_sha256'],'global_native_enabled':False},indent=2))
finally:
 with open('/home/noctis/waydroid-unified-native-20261102.log','ab') as log:
  subprocess.Popen(['runuser','-u','noctis','--','env','XDG_RUNTIME_DIR=/run/user/1000','WAYLAND_DISPLAY=wayland-0','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus','waydroid','show-full-ui'],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
print((b/'controlled-deployed.json').read_text())
