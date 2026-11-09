from pathlib import Path
import subprocess,hashlib,json,shutil,time
b=Path('/var/lib/waydroid/deploy-backups/20261102-unified-native');b.mkdir(exist_ok=True)
t=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
assert (t/'applications-baseline.exit').read_text().strip()=='0'
assert not (b/'before.json').exists(),'Do not replace the original deployment snapshot'
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
def get(args):return subprocess.check_output(a+args,text=True,timeout=45)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
root=Path('/var/lib/waydroid');lib=root/'overlay_rw/system/system/lib64/libberberis_arm64.so'
assert sha(lib)=='83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098'
assert get(['getprop','sys.boot_completed']).strip()=='1'
shutil.copy2(lib,b/'libberberis_arm64.so.before')
r={'time':time.strftime('%Y-%m-%dT%H:%M:%S%z'),'library_sha256':sha(lib),'overlays':{str(p.relative_to(root/'overlay_rw')):sha(p) for p in (root/'overlay_rw').rglob('*') if p.is_file()},'properties':get(['getprop']),'packages':get(['pm','list','packages','-U']),'layers':get(['settings','get','global','gpu_debug_layers']),'app':get(['settings','get','global','gpu_debug_app']),'enable':get(['settings','get','global','enable_gpu_debug_layers']),'selinux':get(['getenforce']),'boot_id':Path('/proc/sys/kernel/random/boot_id').read_text(),'config':{}}
for name in ['waydroid.cfg','waydroid_base.prop']:
 shutil.copy2(root/name,b/(name+'.before'));r['config'][name]=sha(root/name)
(b/'before.json').write_text(json.dumps(r,indent=2));(b/'properties-at-deploy.txt').write_text(r['properties'])
print(json.dumps({'backed_up_runtime':r['library_sha256'],'overlay_files':len(r['overlays']),'packages':len(r['packages'].splitlines())}))
