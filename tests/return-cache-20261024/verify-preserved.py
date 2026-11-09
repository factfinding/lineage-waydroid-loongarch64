import pathlib,subprocess,json,hashlib,re,time
B=pathlib.Path('/var/lib/waydroid/deploy-backups/20261024-return-cache');D=pathlib.Path('/home/noctis/.local/share/waydroid/data');R=pathlib.Path('/var/lib/waydroid/rootfs');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];old=json.loads((B/'before.json').read_text())
def a(args):
 r=subprocess.run(A+args,capture_output=True,text=True,timeout=40);assert r.returncode==0,(args,r.stdout,r.stderr);return r.stdout+r.stderr
assert a(['getprop','sys.boot_completed']).strip()=='1'
assert a(['getprop','init.svc.berberis_aot']).strip()=='running'
assert a(['getenforce'])==old['selinux']
packages=a(['pm','list','packages','-U']);assert set(packages.splitlines())==set(old['packages'].splitlines())
props=a(['getprop']);parse=lambda t:dict(re.findall(r'^\[([^]]+)\]: \[([^]]*)\]$',t,re.M));p0,p1=parse(old['properties']),parse(props)
preserved={k:v for k,v in p0.items() if k.startswith(('berberis.','persist.berberis.')) or k=='persist.waydroid.multi_windows'}
assert all(p1.get(k)==v for k,v in preserved.items())
assert not p1.get('berberis.return_cache') and not p1.get('persist.berberis.return_cache')
assert not p1.get('persist.berberis.aot_fs_verity')
for n,h in old['config'].items():assert hashlib.sha256((pathlib.Path('/var/lib/waydroid')/n).read_bytes()).hexdigest()==h
for n,h in old['files'].items():assert hashlib.sha256((R/n).read_bytes()).hexdigest()==h,n
assert pathlib.Path('/proc/sys/kernel/random/boot_id').read_text()==old['boot_id']
assert not (D/'app/.return-cache-fixture-20261024').exists()
assert not (D/'local/tmp/return-cache-20261024/store').exists()
crash=a(['logcat','-b','crash','-d','-v','threadtime']);(B/'final-crash.log').write_text(crash)
r={'time':time.strftime('%Y-%m-%dT%H:%M:%S%z'),'deployed':False,'reason':'No stable performance benefit; experimental default off','runtime_sha256':old['files']['system/lib64/libberberis_arm64.so'],'all_six_component_hashes_preserved':True,'boot_completed':True,'broker':'running','packages_retained':len(packages.splitlines()),'selinux':old['selinux'].strip(),'fs_verity':'auto default','preserved_properties':preserved,'config_hashes_preserved':True,'host_boot_id':old['boot_id'].strip(),'crash':crash,'test_fixture_cleaned':True}
(B/'preserved-check.json').write_text(json.dumps(r,indent=2));print(json.dumps(r,indent=2))
