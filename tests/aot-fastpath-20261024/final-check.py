import pathlib,subprocess,json,hashlib,re,time,shutil
B=pathlib.Path('/var/lib/waydroid/deploy-backups/20261024-aot-fastpath');D=pathlib.Path('/home/noctis/.local/share/waydroid/data');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];old=json.loads((B/'before.json').read_text())
def a(args):
 r=subprocess.run(A+args,capture_output=True,text=True,timeout=40);assert r.returncode==0,(args,r.stdout,r.stderr);return r.stdout+r.stderr
assert a(['getprop','sys.boot_completed']).strip()=='1'
assert a(['getprop','init.svc.berberis_aot']).strip()=='running'
assert a(['getenforce'])==old['selinux']
packages=a(['pm','list','packages','-U']);assert set(packages.splitlines())==set(old['packages'].splitlines())
props=a(['getprop']);parse=lambda t:dict(re.findall(r'^\[([^]]+)\]: \[([^]]*)\]$',t,re.M));p0,p1=parse(old['properties']),parse(props)
preserved={k:v for k,v in p0.items() if k.startswith(('berberis.','persist.berberis.')) or k=='persist.waydroid.multi_windows'}
assert all(p1.get(k)==v for k,v in preserved.items()),(preserved,{k:p1.get(k) for k in preserved})
assert not p1.get('persist.berberis.aot_fs_verity')
for n,h in old['config'].items():assert hashlib.sha256((pathlib.Path('/var/lib/waydroid')/n).read_bytes()).hexdigest()==h
expected=json.loads((B/'deployed.json').read_text())['sha256'];assert hashlib.sha256(pathlib.Path('/var/lib/waydroid/rootfs/system/lib64/libberberis_arm64.so').read_bytes()).hexdigest()==expected
for n,h in old['files'].items():
 if n!='system/lib64/libberberis_arm64.so':assert hashlib.sha256((pathlib.Path('/var/lib/waydroid/rootfs')/n).read_bytes()).hexdigest()==h
assert pathlib.Path('/proc/sys/kernel/random/boot_id').read_text()==old['boot_id']
assert not (D/'app/.aot-fastpath-fixture-20261024').exists()
assert not (D/'local/tmp/aot-fastpath-20261024/store').exists()
crash=a(['logcat','-b','crash','-d','-v','threadtime']);(B/'final-crash.log').write_text(crash)
logs=a(['logcat','-d','-v','threadtime','-s','berberis:I','BerberisAotManager:V']);(B/'final-services.log').write_text(logs)
manager=a(['dumpsys','package','com.android.berberis.aot']);assert 'PERSISTENT' in manager
private=list((D/'misc/berberis-aot').glob('private-*/*.aot'))
r={'time':time.strftime('%Y-%m-%dT%H:%M:%S%z'),'boot_completed':True,'broker':'running','manager_persistent':True,'packages_retained':len(packages.splitlines()),'selinux':old['selinux'].strip(),'fs_verity':'auto default','runtime_sha256':expected,'preserved_properties':preserved,'config_hashes_preserved':True,'host_boot_id':old['boot_id'].strip(),'private_artifacts':len(private),'private_artifact_bytes':sum(p.stat().st_size for p in private),'disk_free_bytes':shutil.disk_usage(D).free,'crash':crash,'test_fixture_cleaned':True}
(B/'final-check.json').write_text(json.dumps(r,indent=2));(B/'final-packages.txt').write_text(packages);(B/'final-properties.txt').write_text(props);print(json.dumps(r,indent=2))
