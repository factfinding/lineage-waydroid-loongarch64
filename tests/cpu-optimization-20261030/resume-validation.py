import pathlib,subprocess,os,time,json,shutil,statistics
b=pathlib.Path('/home/noctis/.local/share/waydroid/data/local/tmp/cpu-optimization-20261030')
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--','env']
os.sched_setaffinity(0,{2})
# Dedicated fresh-exec test uses only a newly created private cache.
cache=b/'cross-exec2';cache.mkdir(mode=0o700,exist_ok=False);g='/data/local/tmp/cpu-optimization-20261030/'
for tag,env,pattern in [
 ('cross-exec2',['BERBERIS_CODE_CACHE=1','BERBERIS_CODE_CACHE_DIR='+g+'cross-exec2','BERBERIS_CODE_CACHE_EXEC_TEST='+g+'cross-exec2','BERBERIS_MODE=lite-translate-or-interpret','BERBERIS_INTEGER_IR=1'],'PersistentCodeRuntime.ReusesOptimizedCodeAcrossExec'),
 ('large-aot',['BERBERIS_AOT_STRESS=1'],'MappedAotTest.MoreThan64MiBOfCodeLoadsTheLastWindowOnDemand'),
 ('sigchain',['LD_PRELOAD=/apex/com.android.art/lib64/libsigchain.so'],'HostBridgeBoundaryTest.*-HostBridgeBoundaryTest.IndependentCostBenchmark')]:
 r=subprocess.run(a+env+[g+'candidate3/tests','--gtest_filter='+pattern],capture_output=True,text=True,timeout=180)
 (b/(tag+'.log')).write_text(r.stdout+r.stderr);(b/(tag+'.exit')).write_text(str(r.returncode));assert r.returncode==0,(tag,r.stdout[-3000:],r.stderr)
 print(tag,'passed',flush=True)
expected=[{'workload': 'decimal_parse', 'iterations': 1, 'checksum': 53067264, 'errors': 0, 'first_ns': 787, 'warmup_ns': 434388, 'elapsed_ns': 440, 'cpu_us': 801, 'maxrss_kb': 18768}, {'workload': 'hash_bytes', 'iterations': 1, 'checksum': 1994935749, 'errors': 0, 'first_ns': 1609, 'warmup_ns': 2022372, 'elapsed_ns': 1543, 'cpu_us': 2497, 'maxrss_kb': 18768}, {'workload': 'rle_expand', 'iterations': 1, 'checksum': 104864512, 'errors': 0, 'first_ns': 718, 'warmup_ns': 750460, 'elapsed_ns': 606, 'cpu_us': 1245, 'maxrss_kb': 18768}, {'workload': 'pointer_chase', 'iterations': 1, 'checksum': 522240, 'errors': 0, 'first_ns': 3878, 'warmup_ns': 4592178, 'elapsed_ns': 3851, 'cpu_us': 5117, 'maxrss_kb': 18768}, {'workload': 'vector_mix', 'iterations': 1, 'checksum': 6973819596, 'errors': 0, 'first_ns': 935, 'warmup_ns': 966607, 'elapsed_ns': 903, 'cpu_us': 1380, 'maxrss_kb': 18768}, {'workload': 'float_dot', 'iterations': 1, 'checksum': 35840, 'errors': 0, 'first_ns': 1616, 'warmup_ns': 1711325, 'elapsed_ns': 1555, 'cpu_us': 2208, 'maxrss_kb': 18768}, {'workload': 'indirect_calls', 'iterations': 1, 'checksum': 1900285283, 'errors': 0, 'first_ns': 1082, 'warmup_ns': 1058807, 'elapsed_ns': 990, 'cpu_us': 1433, 'maxrss_kb': 18768}, {'workload': 'atomic_update', 'iterations': 1, 'checksum': 455936, 'errors': 0, 'first_ns': 1853, 'warmup_ns': 2040256, 'elapsed_ns': 1807, 'cpu_us': 2470, 'maxrss_kb': 18768}];rows=[]
guest='/data/local/tmp/berberis-workloads-1792911502308219170/workloads-arm64'
for trial in range(3):
 for tag in (['baseline3','candidate3'] if trial%2==0 else ['candidate3','baseline3']):
  for i,ref in enumerate(expected):
   env=['LD_LIBRARY_PATH='+g+tag,'BERBERIS_MODE=lite-translate-or-interpret','BERBERIS_INTEGER_IR=1','BERBERIS_PROFILING=0','BERBERIS_HOT_PROFILE_DIR=','BERBERIS_FALLBACK_MONITOR=0','BERBERIS_CODE_CACHE=0','BERBERIS_GEAR_SWITCH_THRESHOLD=1000','BERBERIS_MAX_REGION_INSNS=64','BERBERIS_JIT_THRESHOLD=4']
   r=subprocess.run(a+env+[g+tag+'/runner',guest,str(i),'2000'],capture_output=True,text=True,timeout=90)
   assert r.returncode==0,(tag,i,r.stdout,r.stderr)
   row=json.loads(r.stdout);assert row['checksum']==ref['checksum'] and row['errors']==0,row
   row.update(tag=tag,trial=trial);rows.append(row)
summary={}
for ref in expected:
 name=ref['workload'];v={t:statistics.median(r['elapsed_ns'] for r in rows if r['workload']==name and r['tag']==t) for t in ['baseline3','candidate3']}
 v['percent']=(v['candidate3']/v['baseline3']-1)*100;summary[name]=v
(b/'workloads.json').write_text(json.dumps({'rows':rows,'summary':summary},indent=2));print(json.dumps(summary,indent=2),flush=True)
(b/'validation.exit').write_text('0')
