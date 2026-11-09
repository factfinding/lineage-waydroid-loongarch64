from remote import *
import base64
script=r'''from pathlib import Path
import subprocess,json,os,statistics
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/hotpath-optimization-20261030')
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];g='/data/local/tmp/hotpath-optimization-20261030/'
os.sched_setaffinity(0,{2})
subprocess.run(a+['input','keyevent','KEYCODE_HOME'],check=True)
rows=[]
for trial in range(12):
 for tag in (['baseline','candidate5'] if trial%2==0 else ['candidate5','baseline']):
  env=['LD_LIBRARY_PATH='+g+tag,'BERBERIS_MODE=lite-translate-or-interpret','BERBERIS_INTEGER_IR=1','BERBERIS_PROFILING=0','BERBERIS_HOT_PROFILE_DIR=','BERBERIS_FALLBACK_MONITOR=0','BERBERIS_CODE_CACHE=0','BERBERIS_GEAR_SWITCH_THRESHOLD=1000','BERBERIS_MAX_REGION_INSNS=64','BERBERIS_JIT_THRESHOLD=4']
  r=subprocess.run(a+['env']+env+[g+tag+'/runner','/data/local/tmp/berberis-workloads-1792911502308219170/workloads-arm64','1','100000'],capture_output=True,text=True,timeout=90)
  assert r.returncode==0,(tag,r.stdout,r.stderr)
  row=json.loads(r.stdout);assert row['checksum']==1994935749 and row['errors']==0
  row.update(tag=tag,trial=trial);rows.append(row)
 v={tag:statistics.median(x['elapsed_ns'] for x in rows if x['tag']==tag) for tag in ['baseline','candidate5']}
 v['percent']=100*(v['candidate5']/v['baseline']-1)
 (b/'hash-retest.json').write_text(json.dumps({'background':'Android HOME; game not stopped/killed','iterations':100000,'rows':rows,'summary':v},indent=2))
 print(trial,v,flush=True)
(b/'hash-retest.exit').write_text('0')
'''
run('''from pathlib import Path
import subprocess
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/hotpath-optimization-20261030');p=b/'hash-retest.py';p.write_text(SCRIPT)
with (b/'hash-retest.log').open('wb') as f:r=subprocess.Popen(['python3',str(p)],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print('Started',r.pid)
'''.replace('SCRIPT',repr(script)),True)
