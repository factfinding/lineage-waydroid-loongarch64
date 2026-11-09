from pathlib import Path
import subprocess,os
B=Path('/var/lib/waydroid/deploy-backups/20261025-async-preinstall');T=Path('/home/noctis/.local/share/waydroid/data/local/tmp/async-preinstall-20261025');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
assert (B/'baseline-bench.exit').read_text()=='0'
os.sched_setaffinity(0,{2,3,4,5})
with (T/'async-bench.log').open('w') as f:r=subprocess.run(A+['env','BERBERIS_SCHEDULING_BENCH=1','/data/local/tmp/async-preinstall-20261025/candidate/tests','--gtest_filter=PersistentCodeCacheTest.LargeModuleForegroundSchedulingBenchmark'],stdout=f,stderr=subprocess.STDOUT,timeout=1200)
(T/'async-bench.exit').write_text(str(r.returncode));print((T/'async-bench.log').read_text()[-5000:],flush=True);assert r.returncode==0
