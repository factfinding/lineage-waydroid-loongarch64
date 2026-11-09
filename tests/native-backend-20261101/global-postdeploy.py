from pathlib import Path
import subprocess,json,hashlib,re,time
b=Path('/var/lib/waydroid/deploy-backups/20261102-unified-native');root=Path('/var/lib/waydroid');t=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101');before=json.loads((b/'before.json').read_text());a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
def call(args,timeout=40):return subprocess.run(a+args,check=True,capture_output=True,text=True,timeout=timeout).stdout
limit=time.monotonic()+180
while time.monotonic()<limit:
 try:
  if call(['getprop','sys.boot_completed']).strip()=='1':break
 except subprocess.SubprocessError:pass
 time.sleep(2)
else:raise RuntimeError('Android boot not complete; inspect before proceeding')
saved=dict(re.findall(r'^\[([^]]+)\]: \[([^]]*)\]$',(b/'properties-at-deploy.txt').read_text(),re.M))
keys=[k for k in saved if k.startswith(('berberis.','debug.genshin.','debug.mesa.')) and k != 'berberis.unified_native']
restored={}
for k in keys:
 actual=call(['getprop',k]).rstrip('\n')
 if actual!=saved[k]:call(['setprop',k,saved[k]]);restored[k]={'from':actual,'to':saved[k]}
for k in keys:assert call(['getprop',k]).rstrip('\n')==saved[k],k
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
expected=json.loads((t/'app-acceptance-candidate.json').read_text())['sha256']
assert sha(root/'rootfs/system/lib64/libberberis_arm64.so')==expected
for n,h in before['overlays'].items():
 assert sha(root/'overlay_rw'/n)==(expected if n=='system/system/lib64/libberberis_arm64.so' else h),n
for n,h in json.loads((b/'global-config.json').read_text())['sha256'].items():assert sha(root/n)==h,n
assert set(call(['pm','list','packages','-U']).splitlines())==set(before['packages'].splitlines())
for key,old in [('gpu_debug_layers','layers'),('gpu_debug_app','app'),('enable_gpu_debug_layers','enable')]:assert call(['settings','get','global',key])==before[old],key
assert call(['getenforce'])==before['selinux']
assert Path('/proc/sys/kernel/random/boot_id').read_text()==before['boot_id']
for k,v in saved.items():
 if k.startswith(('persist.berberis.','persist.waydroid.')):assert call(['getprop',k]).rstrip('\n')==v,k
assert call(['getprop','berberis.unified_native']).strip()=='1'
r={'sha256':expected,'restored_runtime_properties':restored,'packages_unchanged':True,'other_overlays_unchanged':True,'global_config_verified':True,'gpu_layers_unchanged':True,'host_not_rebooted':True,'boot_completed':True,'processes':call(['ps','-A']),'crash':call(['logcat','-b','crash','-d','-v','threadtime'])}
(b/'global-postdeploy.json').write_text(json.dumps(r,indent=2))
print(json.dumps({k:v for k,v in r.items() if k not in ['processes','crash']},indent=2));print('crash buffer characters',len(r['crash']))
