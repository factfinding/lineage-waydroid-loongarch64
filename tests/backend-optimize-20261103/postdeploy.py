from pathlib import Path
import subprocess,json,hashlib,time,sys,re
b=Path('/home/noctis/backend-optimize-20261103');t=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101');root=Path('/var/lib/waydroid');backup=Path('/var/lib/waydroid/deploy-backups/20261103-hotpaths');before=json.loads((backup/'before.json').read_text());h=json.loads((b/'native84d-hashes.json').read_text())
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
def call(args,check=True,timeout=90):
 r=subprocess.run(a+args,capture_output=True,text=True,timeout=timeout)
 if check:assert r.returncode==0,(args,r.stderr)
 return r.stdout
for _ in range(60):
 if call(['getprop','sys.boot_completed'],False).strip()=='1':break
 time.sleep(1)
assert call(['getprop','sys.boot_completed']).strip()=='1'
assert call(['sha256sum','/system/lib64/libberberis_arm64.so']).split()[0]==h['libberberis_arm64.so']
assert call(['getprop','berberis.unified_native']).strip()=='1'
assert call(['getprop','berberis.profiling']).strip()==''
for key,value in re.findall(r'^\[(berberis\.[^]]+)\]: \[(.*)\]$',before['properties'],re.M):
 assert call(['getprop',key]).strip()==value,(key,value)
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
for k,v in before['config'].items():assert sha(root/k)==v,k
for k,v in before['overlays'].items():assert sha(root/'overlay_rw'/k)==(h['libberberis_arm64.so'] if k=='system/system/lib64/libberberis_arm64.so' else v),k
for k,v in before['gpu'].items():assert call(['settings','get','global',k])==v,k
assert call(['getenforce'])==before['selinux']
assert set(call(['pm','list','packages','-U']).splitlines())==set(before['packages'].splitlines())
apps=json.loads((t/'application-inventory.json').read_text())['apps'];rows=[]
for package in ['com.android.chrome','com.example.dav1dprobe','tv.danmaku.bili']:
 app=next(x for x in apps if x['package']==package)
 call(['am','force-stop',package]);oldcrash=set(call(['logcat','-b','crash','-d','-t','200','-v','threadtime'],False).splitlines())
 start=time.time();output=call(['am','start','-W','-n',app['launcher']],False);time.sleep(5);pids=call(['pidof',package],False).split();mapped=[]
 for pid in pids:
  if 'libberberis_arm64.so' in call(['cat','/proc/'+pid+'/maps'],False):mapped.append(pid)
 crash=[x for x in call(['logcat','-b','crash','-d','-t','200','-v','threadtime'],False).splitlines() if x not in oldcrash and any(re.search(r'\s'+pid+r'\s',x) for pid in pids)]
 rows.append({'package':package,'start':start,'output':output,'pids':pids,'runtime_mapped_pids':mapped,'new_crash_lines':crash});(b/'applications.json').write_text(json.dumps(rows,indent=2));print(rows[-1],flush=True)
 assert pids and mapped and not crash,rows[-1]
 call(['am','force-stop',package])
app=next(x for x in apps if x['package']=='com.miHoYo.ys.bilibili');print(call(['am','start','-W','--windowingMode','5','-n',app['launcher']],False),flush=True)
(b/'postdeploy.json').write_text(json.dumps({'time':time.time(),'runtime_sha256':h['libberberis_arm64.so'],'global_native':'1','configs_unchanged':True,'gpu_layers_unchanged':True,'other_overlays_unchanged':True,'smoke':rows},indent=2));(b/'postdeploy.exit').write_text('0')
