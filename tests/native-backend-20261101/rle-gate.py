import pathlib,subprocess,os,time,json,shutil,statistics
b=pathlib.Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--','env'];g='/data/local/tmp/native-backend-20261101/'
os.sched_setaffinity(0,{2})
expected=[{'workload': 'decimal_parse', 'iterations': 1, 'checksum': 53067264, 'errors': 0, 'first_ns': 787, 'warmup_ns': 434388, 'elapsed_ns': 440, 'cpu_us': 801, 'maxrss_kb': 18768}, {'workload': 'hash_bytes', 'iterations': 1, 'checksum': 1994935749, 'errors': 0, 'first_ns': 1609, 'warmup_ns': 2022372, 'elapsed_ns': 1543, 'cpu_us': 2497, 'maxrss_kb': 18768}, {'workload': 'rle_expand', 'iterations': 1, 'checksum': 104864512, 'errors': 0, 'first_ns': 718, 'warmup_ns': 750460, 'elapsed_ns': 606, 'cpu_us': 1245, 'maxrss_kb': 18768}, {'workload': 'pointer_chase', 'iterations': 1, 'checksum': 522240, 'errors': 0, 'first_ns': 3878, 'warmup_ns': 4592178, 'elapsed_ns': 3851, 'cpu_us': 5117, 'maxrss_kb': 18768}, {'workload': 'vector_mix', 'iterations': 1, 'checksum': 6973819596, 'errors': 0, 'first_ns': 935, 'warmup_ns': 966607, 'elapsed_ns': 903, 'cpu_us': 1380, 'maxrss_kb': 18768}, {'workload': 'float_dot', 'iterations': 1, 'checksum': 35840, 'errors': 0, 'first_ns': 1616, 'warmup_ns': 1711325, 'elapsed_ns': 1555, 'cpu_us': 2208, 'maxrss_kb': 18768}, {'workload': 'indirect_calls', 'iterations': 1, 'checksum': 1900285283, 'errors': 0, 'first_ns': 1082, 'warmup_ns': 1058807, 'elapsed_ns': 990, 'cpu_us': 1433, 'maxrss_kb': 18768}, {'workload': 'atomic_update', 'iterations': 1, 'checksum': 455936, 'errors': 0, 'first_ns': 1853, 'warmup_ns': 2040256, 'elapsed_ns': 1807, 'cpu_us': 2470, 'maxrss_kb': 18768}];rows=[]
guest='/data/local/tmp/berberis-workloads-1792911502308219170/workloads-arm64'
for trial in range(7):
 for tag in (['off','on','gate'] if trial%2==0 else ['gate','on','off']):
  for i,ref in enumerate(expected):
   if i != 2: continue
   candidate='native5' if tag=='gate' else 'native4'
   env=['LD_LIBRARY_PATH='+g+candidate,'BERBERIS_UNIFIED_NATIVE='+('0' if tag=='off' else '1'),'BERBERIS_MODE=lite-translate-or-interpret','BERBERIS_INTEGER_IR=1','BERBERIS_PROFILING=0','BERBERIS_HOT_PROFILE_DIR=','BERBERIS_FALLBACK_MONITOR=0','BERBERIS_CODE_CACHE=0','BERBERIS_GEAR_SWITCH_THRESHOLD=1000','BERBERIS_MAX_REGION_INSNS=64','BERBERIS_JIT_THRESHOLD=4']
   r=subprocess.run(a+env+[g+candidate+'/runner',guest,str(i),'100000'],capture_output=True,text=True,timeout=90)
   assert r.returncode==0,(tag,i,r.stdout,r.stderr)
   row=json.loads(r.stdout);assert row['checksum']==ref['checksum'] and row['errors']==0,row
   row.update(tag=tag,trial=trial);rows.append(row)
summary={}
for ref in expected:
 if ref['workload'] != 'rle_expand': continue
 name=ref['workload'];v={t:statistics.median(r['elapsed_ns'] for r in rows if r['workload']==name and r['tag']==t) for t in ['off','on','gate']}
 v['percent']=(v['on']/v['off']-1)*100;v['gate_percent']=(v['gate']/v['off']-1)*100;summary[name]=v
(b/'rle-gate.json').write_text(json.dumps({'rows':rows,'summary':summary},indent=2));print(json.dumps(summary,indent=2),flush=True)
(b/'rle-gate.exit').write_text('0')
