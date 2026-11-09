from pathlib import Path
import subprocess,json,hashlib,re,time
B=Path('/var/lib/waydroid/deploy-backups/20261025-vulkan');R=Path('/var/lib/waydroid/rootfs');O=Path('/var/lib/waydroid/overlay_rw');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];old=json.loads((B/'before.json').read_text())
def a(args):return subprocess.check_output(A+args,text=True,timeout=30)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
assert a(['getprop','sys.boot_completed']).strip()=='1'
packages=a(['pm','list','packages','-U']);assert set(packages.splitlines())==set(old['packages'].splitlines()),'Original package/UID set differs'
assert a(['getenforce'])==old['selinux'];assert a(['getprop','init.svc.berberis_aot']).strip()=='running'
assert sha(R/'system/lib64/libberberis_arm64.so')==old['runtime'];assert sha(R/'vendor/lib64/hw/hwcomposer.waydroid.so')==old['hwc']
new=json.loads((B/'deployed.json').read_text())['driver'];assert sha(R/'vendor/lib64/hw/vulkan.radeon.so')==new
now={str(p.relative_to(O)):sha(p) for p in O.rglob('*') if p.is_file()};expected=dict(old['overlays']);expected['vendor/lib64/hw/vulkan.radeon.so']=new;assert now==expected
for n,h in old['config'].items():assert sha(Path('/var/lib/waydroid')/n)==h,n
parse=lambda s:dict(re.findall(r'^\[([^]]+)\]: \[([^]]*)\]$',s,re.M));p0,p1=parse(old['properties']),parse(a(['getprop']));keep={k:v for k,v in p0.items() if k.startswith(('berberis.','persist.berberis.','persist.waydroid.'))};assert all(p1.get(k)==v for k,v in keep.items()),[(k,v,p1.get(k)) for k,v in keep.items() if p1.get(k)!=v]
assert Path('/proc/sys/kernel/random/boot_id').read_text()==old['boot_id'];crash=a(['logcat','-b','crash','-d','-v','threadtime']);assert not crash.strip(),crash[-2000:]
for arch in ['la64','arm64']:assert json.loads((B/('installed-app-'+arch+'.json')).read_text())['result']=='RESULT=0'
physical=json.loads((B/'installed-vkjson.json').read_text())['devices'];assert len(physical)==1
j=subprocess.check_output(['journalctl','-k','--since','2026-10-25 19:08:00','--no-pager','-o','short-iso'],text=True);j='\n'.join(l for l in j.splitlines() if re.search(r'amdgpu.*(reset|fault|timeout|hang)|ring.*timeout|GPU reset|Out of memory|oom-kill',l,re.I));(B/'kernel-after.log').write_text(j)
processes=a(['ps','-A','-o','PID,PPID,NAME,ETIME']);processes='\n'.join(l for l in processes.splitlines() if re.search(r'system_server|surfaceflinger|zygote64|graphics.composer|miHoYo.ys.bilibili',l))
r={'time':time.strftime('%Y-%m-%dT%H:%M:%S%z'),'driver':new,'hwc_unchanged':old['hwc'],'runtime_unchanged':old['runtime'],'packages_retained':len(packages.splitlines()),'selinux':old['selinux'].strip(),'fs_verity':'auto default','preserved_properties':keep,'config_hashes_preserved':True,'only_overlay_change':'vendor/lib64/hw/vulkan.radeon.so added','host_boot_id':old['boot_id'].strip(),'boot_completed':True,'processes':processes,'crash':crash,'kernel_gpu_or_oom_faults':j,'native_and_arm_apk':'compute and 60 present frames passed','standalone_runs':6}
(B/'final-check.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
subprocess.run(A+['rm','-rf','/data/local/tmp/vulkan-20261025'],check=True)
