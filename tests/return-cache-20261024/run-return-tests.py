from pathlib import Path
import subprocess,time,json,shutil,os
os.sched_setaffinity(0,{2})
B=Path('/home/noctis/.local/share/waydroid/data/local/tmp/return-cache-20261024');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];G='/data/local/tmp/return-cache-20261024/candidate'
if (B/'return-unit.log').exists():
 old=B/('attempt-'+str(time.time_ns()));old.mkdir()
 for p in list(B.glob('return-*.log'))+list(B.glob('return-*.exit')):shutil.move(p,old/p.name)
for tag,env,pattern in [('return-unit',[],'ReturnCacheTest.*-ReturnCacheTest.PerformanceComparison'),('return-bench',['BERBERIS_RETURN_BENCH=1'],'ReturnCacheTest.PerformanceComparison')]:
 subprocess.run(['lxc-unfreeze','-P','/var/lib/waydroid/lxc','-n','waydroid'],capture_output=True)
 with (B/(tag+'.log')).open('w') as f:r=subprocess.run(A+['env',*env,G+'/tests','--gtest_filter='+pattern],stdout=f,stderr=subprocess.STDOUT,timeout=180)
 (B/(tag+'.exit')).write_text(str(r.returncode));print(tag,r.returncode,(B/(tag+'.log')).read_text()[-5000:],flush=True);assert r.returncode==0
