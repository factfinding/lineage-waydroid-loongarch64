import pathlib,subprocess,os,json,hashlib
b=pathlib.Path('/var/lib/waydroid/deploy-backups/20261031-vector-fp-optimization')
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--','env']
g='/data/local/tmp/vector-fp-optimization-20261031/'
expected=[{'workload': 'decimal_parse', 'iterations': 1, 'checksum': 53067264, 'errors': 0, 'first_ns': 787, 'warmup_ns': 434388, 'elapsed_ns': 440, 'cpu_us': 801, 'maxrss_kb': 18768}, {'workload': 'hash_bytes', 'iterations': 1, 'checksum': 1994935749, 'errors': 0, 'first_ns': 1609, 'warmup_ns': 2022372, 'elapsed_ns': 1543, 'cpu_us': 2497, 'maxrss_kb': 18768}, {'workload': 'rle_expand', 'iterations': 1, 'checksum': 104864512, 'errors': 0, 'first_ns': 718, 'warmup_ns': 750460, 'elapsed_ns': 606, 'cpu_us': 1245, 'maxrss_kb': 18768}, {'workload': 'pointer_chase', 'iterations': 1, 'checksum': 522240, 'errors': 0, 'first_ns': 3878, 'warmup_ns': 4592178, 'elapsed_ns': 3851, 'cpu_us': 5117, 'maxrss_kb': 18768}, {'workload': 'vector_mix', 'iterations': 1, 'checksum': 6973819596, 'errors': 0, 'first_ns': 935, 'warmup_ns': 966607, 'elapsed_ns': 903, 'cpu_us': 1380, 'maxrss_kb': 18768}, {'workload': 'float_dot', 'iterations': 1, 'checksum': 35840, 'errors': 0, 'first_ns': 1616, 'warmup_ns': 1711325, 'elapsed_ns': 1555, 'cpu_us': 2208, 'maxrss_kb': 18768}, {'workload': 'indirect_calls', 'iterations': 1, 'checksum': 1900285283, 'errors': 0, 'first_ns': 1082, 'warmup_ns': 1058807, 'elapsed_ns': 990, 'cpu_us': 1433, 'maxrss_kb': 18768}, {'workload': 'atomic_update', 'iterations': 1, 'checksum': 455936, 'errors': 0, 'first_ns': 1853, 'warmup_ns': 2040256, 'elapsed_ns': 1807, 'cpu_us': 2470, 'maxrss_kb': 18768}];rows=[]
guest='/data/local/tmp/berberis-workloads-1792911502308219170/workloads-arm64'
for trial in range(1):
 for tag in ['installed']:
  for i,ref in enumerate(expected):
   env=['BERBERIS_MODE=lite-translate-or-interpret','BERBERIS_INTEGER_IR=1','BERBERIS_PROFILING=0','BERBERIS_HOT_PROFILE_DIR=','BERBERIS_FALLBACK_MONITOR=0','BERBERIS_CODE_CACHE=0','BERBERIS_GEAR_SWITCH_THRESHOLD=1000','BERBERIS_MAX_REGION_INSNS=64','BERBERIS_JIT_THRESHOLD=4']
   r=subprocess.run(a+env+['/system/bin/berberis_program_runner_arm64',guest,str(i),'100'],capture_output=True,text=True,timeout=90)
   assert r.returncode==0,(tag,i,r.stdout,r.stderr)
   row=json.loads(r.stdout);assert row['checksum']==ref['checksum'] and row['errors']==0,row
   row.update(tag=tag,trial=trial);rows.append(row)

sha=hashlib.sha256(pathlib.Path('/var/lib/waydroid/rootfs/system/lib64/libberberis_arm64.so').read_bytes()).hexdigest()
assert sha==json.loads((b/'candidate-hashes.json').read_text())['libberberis_arm64.so']
(b/'installed-workloads.json').write_text(json.dumps({'sha256':sha,'library_override':False,'rows':rows},indent=2));print('Installed library:',len(rows),'ARM workloads passed')
r=subprocess.run(a+['/system/bin/am','start','-n','com.miHoYo.ys.bilibili/com.miHoYo.GetMobileInfo.MainActivity'],capture_output=True,text=True,timeout=45)
(b/'game-start.txt').write_text(r.stdout+r.stderr);print(r.stdout,r.stderr);assert r.returncode==0
