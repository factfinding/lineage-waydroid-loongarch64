from pathlib import Path
import subprocess,os,json,hashlib
B=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-bridge-20261025');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];G='/data/local/tmp/native-bridge-20261025/candidate'
os.sched_setaffinity(0,{2})
with (B/'targeted.log').open('w') as f:r=subprocess.run(A+[G+'/tests','--gtest_filter=HostBridgeBoundaryTest.*:GuestForkTest.*:PersistentCacheOrderTest.*'],stdout=f,stderr=subprocess.STDOUT,timeout=120)
(B/'targeted.exit').write_text(str(r.returncode));print((B/'targeted.log').read_text()[-2500:],flush=True);assert r.returncode==0
old='/data/local/tmp/bridge-cache-20261025/candidate/tests'
# Same unchanged IndependentCostBenchmark implementation in both frozen builds.
for round in range(3):
 for label in (['old','new'] if round%2==0 else ['new','old']):
  binary=old if label=='old' else G+'/tests'
  with (B/('bridge-'+label+'-'+str(round)+'.log')).open('w') as f:
   r=subprocess.run(A+['env','BERBERIS_BRIDGE_BENCH=1',binary,'--gtest_filter=HostBridgeBoundaryTest.IndependentCostBenchmark'],stdout=f,stderr=subprocess.STDOUT,timeout=90)
  assert r.returncode==0
  print('bridge benchmark',label,round,'passed',flush=True)
(B/'bridge-bench.exit').write_text('0')
