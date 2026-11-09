from pathlib import Path
import subprocess,traceback,shutil,time
B=Path('/home/noctis/.local/share/waydroid/data/local/tmp/async-preinstall-20261025');A=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];G='/data/local/tmp/async-preinstall-20261025/candidate'
if (B/'full-native.log').exists():
 old=B/('full-attempt-'+str(time.time_ns()));old.mkdir()
 for n in ['full-native.log','full-native.exit','large-aot.log','large-aot.exit']:
  if (B/n).exists():shutil.copy2(B/n,old/n)
try:
 for tag,env,flags in [('full-native',[],[]),('large-aot',['BERBERIS_AOT_STRESS=1'],['--gtest_filter=MappedAotTest.MoreThan64MiBOfCodeLoadsTheLastWindowOnDemand'])]:
  with (B/(tag+'.log')).open('w') as f:r=subprocess.run(A+['env',*env,G+'/tests',*flags],stdout=f,stderr=subprocess.STDOUT,timeout=300)
  (B/(tag+'.exit')).write_text(str(r.returncode));print(tag,r.returncode,(B/(tag+'.log')).read_text()[-3000:],flush=True);assert r.returncode==0
 (B/'tests-complete.exit').write_text('0')
except BaseException:
 traceback.print_exc();(B/'tests-complete.exit').write_text('1');raise
