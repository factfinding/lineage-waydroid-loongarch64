from pathlib import Path
import subprocess
B=Path('/home/noctis/.local/share/waydroid/data/local/tmp/async-preinstall-20261025');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
pattern='AsyncPreinstallTest.*:PersistentCodeCacheTest.ModuleObservation*:PersistentCodeCacheTest.Speculative*:PersistentCodeCacheTest.HostFork*:PersistentCodeCacheTest.Indexed*:PersistentCodeCacheTest.SecondaryIndex*:HostBridgeBoundaryTest.*:GuestForkTest.*'
with (B/'targeted.log').open('w') as f:r=subprocess.run(A+['/data/local/tmp/async-preinstall-20261025/candidate/tests','--gtest_filter='+pattern],stdout=f,stderr=subprocess.STDOUT,timeout=120)
(B/'targeted.exit').write_text(str(r.returncode));print((B/'targeted.log').read_text()[-4500:],flush=True);assert r.returncode==0
