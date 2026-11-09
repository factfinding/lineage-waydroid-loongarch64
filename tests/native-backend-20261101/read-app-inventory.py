from pathlib import Path
import subprocess,json,re
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
def get(args):return subprocess.check_output(a+args,text=True,timeout=20)
packages=[x.removeprefix('package:') for x in get(['pm','list','packages','-3']).splitlines()]
rows=[]
for name in packages:
 s=get(['dumpsys','package',name]);info={'package':name}
 for key in ['primaryCpuAbi','secondaryCpuAbi','nativeLibraryDir','codePath','versionName']:
  m=re.search(r'^\s*'+key+r'=([^\n]+)',s,re.M);info[key]=m[1] if m else None
 launch=get(['cmd','package','resolve-activity','--brief','-a','android.intent.action.MAIN','-c','android.intent.category.LAUNCHER',name]).splitlines()
 info['launcher']=next((x for x in reversed(launch) if '/' in x),None);rows.append(info)
props={k:get(['getprop',k]).strip() for k in ['berberis.mode','berberis.integer_ir','berberis.unified_native','berberis.profiling','sys.boot_completed']}
(b/'application-inventory.json').write_text(json.dumps({'apps':rows,'properties':props},indent=2))
print(json.dumps({'applications':len(rows),'arm64':[r['package'] for r in rows if r['primaryCpuAbi']=='arm64-v8a'],'properties':props}))
