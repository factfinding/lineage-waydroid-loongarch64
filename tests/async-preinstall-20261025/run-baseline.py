from pathlib import Path
import subprocess,os,hashlib
B=Path('/var/lib/waydroid/deploy-backups/20261025-async-preinstall');D=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-bridge-20261025/candidate');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
assert hashlib.sha256((D/'tests').read_bytes()).hexdigest()=='c0e3b8b4ba6c1a07204b095d1607ddff1e1d69e378fcc00b13b8467456477149'
assert hashlib.sha256((D/'libberberis_arm64.so').read_bytes()).hexdigest()=='e7f9bbfecce630f29d2f3e6c04813ed9adf4ddc3ab4d987d41d12b78bb95ea9e'
os.sched_setaffinity(0,{2,3,4,5})
with (B/'baseline-bench.log').open('w') as f:r=subprocess.run(A+['env','BERBERIS_SCHEDULING_BENCH=1','/data/local/tmp/native-bridge-20261025/candidate/tests','--gtest_filter=PersistentCodeCacheTest.LargeModuleForegroundSchedulingBenchmark'],stdout=f,stderr=subprocess.STDOUT,timeout=1200)
(B/'baseline-bench.exit').write_text(str(r.returncode));print((B/'baseline-bench.log').read_text()[-5000:],flush=True);assert r.returncode==0
