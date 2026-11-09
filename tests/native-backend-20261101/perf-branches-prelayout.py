from pathlib import Path
import os,subprocess,json
os.sched_setaffinity(0,{2})
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101');g='/data/local/tmp/native-backend-20261101/'
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--','env']
rows=[]
for trial in range(3):
 for i,checksum in [(0,53067264),(2,104864512)]:
  modes=[('native16','0'),('native14','1'),('native15','1'),('native16','1')]
  if (trial+i)%2:modes.reverse()
  for tag,on in modes:
   env=['LD_LIBRARY_PATH='+g+tag,'BERBERIS_UNIFIED_NATIVE='+on,'BERBERIS_MODE=lite-translate-or-interpret','BERBERIS_INTEGER_IR=1','BERBERIS_PROFILING=0','BERBERIS_HOT_PROFILE_DIR=','BERBERIS_FALLBACK_MONITOR=0','BERBERIS_CODE_CACHE=0','BERBERIS_GEAR_SWITCH_THRESHOLD=1000','BERBERIS_MAX_REGION_INSNS=64','BERBERIS_JIT_THRESHOLD=4']
   r=subprocess.run(['perf','stat','-x,','-e','cycles:u,instructions:u,branches:u,branch-misses:u','--']+a+env+[g+tag+'/runner','/data/local/tmp/berberis-workloads-1792911502308219170/workloads-arm64',str(i),'100000'],capture_output=True,text=True,timeout=90)
   assert r.returncode==0,(r.stdout,r.stderr)
   row=json.loads(r.stdout);assert row['checksum']==checksum and row['errors']==0,row
   counters={}
   for line in r.stderr.splitlines():
    p=line.split(',')
    if len(p)>4 and p[2] in ['cycles:u','instructions:u','branches:u','branch-misses:u']:
     counters[p[2]]={'value':float(p[0]),'running_percent':float(p[4])}
   assert len(counters)==4,r.stderr
   row.update(candidate=tag,on=on,trial=trial,counters=counters,raw=r.stderr);rows.append(row)
   (b/'perf-branches-prelayout.json').write_text(json.dumps(rows,indent=2))
(b/'perf-branches-prelayout.exit').write_text('0')
print('Collected',len(rows),'branch/cycle records',flush=True)
