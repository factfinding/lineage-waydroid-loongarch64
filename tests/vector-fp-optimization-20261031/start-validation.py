from remote import *
import base64
names=['special.py','workloads.py']
payload={n:base64.b64encode((BASE/n).read_text().replace('candidate5','candidate5').encode()).decode() for n in names}
controller=r'''from pathlib import Path
import subprocess,time,traceback,json,statistics,os
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/vector-fp-optimization-20261031')
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--','env']
g='/data/local/tmp/vector-fp-optimization-20261031/'
os.sched_setaffinity(0,{2})
try:
 assert (b/'candidate5-targeted.exit').read_text().strip()=='0'
 (b/'validation.phase').write_text('full regression')
 with (b/'candidate5-full.log').open('wb') as f:
  r=subprocess.run(a+[g+'candidate5/tests'],stdout=f,stderr=subprocess.STDOUT,timeout=600)
 (b/'candidate5-full.exit').write_text(str(r.returncode));assert r.returncode==0
 for name in ['special.py','workloads.py']:
  (b/'validation.phase').write_text(name)
  with (b/(name+'.log')).open('wb') as f:r=subprocess.run(['python3',str(b/name)],stdout=f,stderr=subprocess.STDOUT,timeout=600)
  assert r.returncode==0,name
 (b/'validation.phase').write_text('hotpath counters alternating baseline/candidate')
 rows=[]
 for trial in range(4):
  for tag in (['baselinebench','candidate5'] if trial%2==0 else ['candidate5','baselinebench']):
   r=subprocess.run(a+['BERBERIS_HOTPATH_BENCH=1',g+tag+'/tests','--gtest_filter=HotpathCostTest.*'],capture_output=True,text=True,timeout=90)
   (b/(f'hotbench-{trial}-{tag}.log')).write_text(r.stdout+r.stderr)
   assert r.returncode==0,(tag,r.stdout,r.stderr)
   for line in r.stdout.splitlines():
    if line.startswith('HOTPATH_COST '):
     row=json.loads(line.split(' ',1)[1]);row.update(tag=tag,trial=trial);rows.append(row)
 summary={}
 for fixture in range(5):
  entry={}
  for tag in ['baselinebench','candidate5']:
   subset=[r for r in rows if r['fixture']==fixture and r['tag']==tag and r['round']>0]
   entry[tag]={metric:statistics.median(r[metric]/r['calls'] for r in subset) for metric in ['instructions','cpu_ns']}
   entry[tag]['bytes']=subset[0]['bytes'];entry[tag]['fp_entries']=subset[0]['fp_entries']
  entry['percent']={metric:100*(entry['candidate5'][metric]/entry['baselinebench'][metric]-1) for metric in ['instructions','cpu_ns']}
  summary[fixture]=entry
 (b/'hotpath-comparison.json').write_text(json.dumps({'rows':rows,'summary':summary},indent=2))
 (b/'validation-all.exit').write_text('0');(b/'validation.phase').write_text('complete')
 print(json.dumps(summary,indent=2),flush=True)
except BaseException:
 (b/'validation-all.exit').write_text('1');traceback.print_exc();raise
'''
run('''from pathlib import Path
import subprocess,base64
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/vector-fp-optimization-20261031')
for n,s in PAYLOAD.items():(b/n).write_bytes(base64.b64decode(s))
(b/'validation-controller.py').write_text(CONTROLLER)
with (b/'validation-controller.log').open('wb') as f:p=subprocess.Popen(['python3',str(b/'validation-controller.py')],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print('Validation controller',p.pid)
'''.replace('PAYLOAD',repr(payload)).replace('CONTROLLER',repr(controller)),True)
