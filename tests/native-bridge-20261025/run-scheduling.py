from pathlib import Path
import subprocess,os
B=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-bridge-20261025');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
os.sched_setaffinity(0,{2,3,4,5})
with (B/'scheduling-bench.log').open('w') as f:
 r=subprocess.run(A+['env','BERBERIS_SCHEDULING_BENCH=1','/data/local/tmp/native-bridge-20261025/candidate/tests','--gtest_filter=PersistentCodeCacheTest.LargeModuleForegroundSchedulingBenchmark'],stdout=f,stderr=subprocess.STDOUT,timeout=1200)
(B/'scheduling-bench.exit').write_text(str(r.returncode));print((B/'scheduling-bench.log').read_text()[-6000:],flush=True);assert r.returncode==0
