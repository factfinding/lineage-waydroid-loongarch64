from pathlib import Path
import subprocess,os,time,shutil
B=Path('/home/noctis/.local/share/waydroid/data/local/tmp/bridge-cache-20261025');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];G='/data/local/tmp/bridge-cache-20261025/candidate'
os.sched_setaffinity(0,{2})
if (B/'targeted.log').exists():
 old=B/('attempt-'+str(time.time_ns()));old.mkdir()
 for p in list(B.glob('targeted.*'))+list(B.glob('order-bench.*'))+list(B.glob('bridge-bench.*')):shutil.move(p,old/p.name)
for tag,env,pattern in [('targeted',[],'PersistentCacheOrderTest.*:HostBridgeBoundaryTest.*'),('order-bench',['BERBERIS_CACHE_ORDER_BENCH=1'],'PersistentCacheOrderTest.IndependentBenchmark'),('bridge-bench',['BERBERIS_BRIDGE_BENCH=1'],'HostBridgeBoundaryTest.IndependentCostBenchmark')]:
 subprocess.run(['lxc-unfreeze','-P','/var/lib/waydroid/lxc','-n','waydroid'],capture_output=True)
 with (B/(tag+'.log')).open('w') as f:r=subprocess.run(A+['env',*env,G+'/tests','--gtest_filter='+pattern],stdout=f,stderr=subprocess.STDOUT,timeout=180)
 (B/(tag+'.exit')).write_text(str(r.returncode));print(tag,r.returncode,(B/(tag+'.log')).read_text()[-2000:],flush=True);assert r.returncode==0
