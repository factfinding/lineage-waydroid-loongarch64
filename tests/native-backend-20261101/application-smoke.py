from pathlib import Path
import subprocess,json,time,re,os,hashlib,sys
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
mode=sys.argv[1];assert mode in ['baseline','candidate','global']
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
def call(args,timeout=20,check=True):
 r=subprocess.run(a+args,capture_output=True,text=True,timeout=timeout)
 if check:assert r.returncode==0,(args,r.stderr)
 return r
apps=[x for x in json.loads((b/'application-inventory.json').read_text())['apps'] if x['primaryCpuAbi']=='arm64-v8a' and x['launcher']]
if mode=='global':apps=[x for x in apps if x['package'] in ['com.android.chrome','com.example.dav1dprobe','tv.danmaku.bili','com.miHoYo.ys.bilibili']]
# Keep the game last, so the final visible validation target is predictable.
apps.sort(key=lambda x:(x['package']=='com.miHoYo.ys.bilibili',x['package']))
installed=call(['sha256sum','/system/lib64/libberberis_arm64.so']).stdout.split()[0]
if mode=='baseline':assert installed=='83d22a0a47deddc26914862f7f8e7106da5b3703a19fc7bcab231b4154188098'
else:assert installed==json.loads((b/'app-acceptance-candidate.json').read_text())['sha256']
if mode=='global':assert call(['getprop','berberis.unified_native']).stdout.strip()=='1'
rows=[];saved_profile=call(['getprop','berberis.profiling']).stdout.strip()
try:
 for app in apps:
  package=app['package'];key='berberis.unified_native.'+package
  prior=call(['getprop',key]).stdout.strip();row={'package':package,'mode':mode,'installed_sha256':installed}
  try:
   if mode=='candidate':call(['setprop',key,'1'])
   call(['setprop','berberis.profiling',package])
   call(['am','force-stop',package]);started=time.time()
   try:
    r=call(['am','start','-W','-n',app['launcher']],timeout=15,check=False)
    row.update(start_returncode=r.returncode,start_output=r.stdout+r.stderr)
   except subprocess.TimeoutExpired as e:
    row.update(start_timeout=True,start_output=(e.stdout or b'').decode(errors='replace') if isinstance(e.stdout,bytes) else (e.stdout or ''))
   time.sleep(3)
   p=call(['pidof',package],check=False);row['pids']=p.stdout.split();row['observed_seconds']=time.time()-started
   row['bridge_mapped']=False;row['bridge_map_rows']=[]
   for pid in row['pids']:
    maps=call(['cat','/proc/'+pid+'/maps'],check=False).stdout
    selected=[x for x in maps.splitlines() if 'libberberis_arm64.so' in x]
    row['bridge_map_rows']+=selected;row['bridge_mapped']|=bool(selected)
   logs=call(['logcat','-d','-t','2500','-v','threadtime'],check=False).stdout.splitlines()
   own=[x for x in logs if any(re.search(r'\s'+re.escape(pid)+r'\s',x) for pid in row['pids'])]
   row['backend_samples']=[x for x in own if 'compile-stats' in x or 'unified_' in x][-25:]
   row['native_regions_max']=max([int(v) for x in row['backend_samples'] for v in re.findall(r'unified_regions=(\d+)',x)]+[0])
   row['crash_excerpt']=call(['logcat','-b','crash','-d','-t','100','-v','threadtime'],check=False).stdout
   row['startup_ms']={k:int(v) for k,v in re.findall(r'^(ThisTime|TotalTime|WaitTime): (\d+)',row.get('start_output',''),re.M)}
  except BaseException as error:
   row['harness_error']=repr(error)
  finally:
   if mode=='candidate':call(['setprop',key,prior])
   call(['am','force-stop',package],check=False)
  rows.append(row)
  (b/('applications-'+mode+'.json')).write_text(json.dumps({'mode':mode,'rows':rows},indent=2))
  print(json.dumps({k:row.get(k) for k in ['package','pids','bridge_mapped','native_regions_max','startup_ms','harness_error']}),flush=True)
finally:
 call(['setprop','berberis.profiling',saved_profile])
(b/('applications-'+mode+'.exit')).write_text('0')
