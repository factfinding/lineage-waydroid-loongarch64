from pathlib import Path
import os,subprocess,json,statistics
os.sched_setaffinity(0,{2})
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101');g='/data/local/tmp/native-backend-20261101/'
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--','env']
expected={0:('decimal_parse',53067264),1:('hash_bytes',1994935749),2:('rle_expand',104864512),3:('pointer_chase',522240),6:('indirect_calls',1900285283)}
rows=[]
for trial in range(3):
 for i,(name,checksum) in expected.items():
  for tag in (['off','on'] if (trial+i)%2==0 else ['on','off']):
   env=['LD_LIBRARY_PATH='+g+'native15','BERBERIS_UNIFIED_NATIVE='+('1' if tag=='on' else '0'),'BERBERIS_MODE=lite-translate-or-interpret','BERBERIS_INTEGER_IR=1','BERBERIS_PROFILING=0','BERBERIS_HOT_PROFILE_DIR=','BERBERIS_FALLBACK_MONITOR=0','BERBERIS_CODE_CACHE=0','BERBERIS_GEAR_SWITCH_THRESHOLD=1000','BERBERIS_MAX_REGION_INSNS=64','BERBERIS_JIT_THRESHOLD=4']
   cmd=['perf','stat','-x,','-e','instructions:u,task-clock,context-switches,cpu-migrations','--']+a+env+[g+'native15/runner','/data/local/tmp/berberis-workloads-1792911502308219170/workloads-arm64',str(i),'100000']
   r=subprocess.run(cmd,capture_output=True,text=True,timeout=90)
   assert r.returncode==0,(r.returncode,r.stdout,r.stderr)
   row=json.loads(r.stdout);assert row['checksum']==checksum and row['errors']==0,row
   counts={}
   for line in r.stderr.splitlines():
    parts=line.split(',')
    if len(parts)>2 and parts[2] in ['instructions:u','task-clock','context-switches','cpu-migrations']:
     counts[parts[2]]=float(parts[0])
   assert 'instructions:u' in counts,r.stderr
   row.update(tag=tag,trial=trial,perf=counts,perf_raw=r.stderr);rows.append(row)
   (b/'perf-native15.json').write_text(json.dumps({'rows':rows},indent=2))
summary={}
for _,(name,_) in expected.items():
 d={t:{'instructions':statistics.median(r['perf']['instructions:u'] for r in rows if r['workload']==name and r['tag']==t),'task_ms':statistics.median(r['perf']['task-clock'] for r in rows if r['workload']==name and r['tag']==t),'elapsed_ns':statistics.median(r['elapsed_ns'] for r in rows if r['workload']==name and r['tag']==t)} for t in ['off','on']}
 d['instructions_percent']=(d['on']['instructions']/d['off']['instructions']-1)*100
 d['task_percent']=(d['on']['task_ms']/d['off']['task_ms']-1)*100
 d['elapsed_percent']=(d['on']['elapsed_ns']/d['off']['elapsed_ns']-1)*100
 summary[name]=d
(b/'perf-native15.json').write_text(json.dumps({'rows':rows,'summary':summary},indent=2));(b/'perf-native15.exit').write_text('0');print(json.dumps(summary,indent=2),flush=True)
