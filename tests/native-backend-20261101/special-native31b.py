from pathlib import Path
import subprocess,os,time,json
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101');g='/data/local/tmp/native-backend-20261101/'
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--','env'];os.sched_setaffinity(0,{2})
assert (b/'native31b-full.exit').read_text().strip()=='0'
cache=b/'cross-exec-native31b';cache.mkdir(mode=0o700,exist_ok=False)
for name,env,pattern in [
('cross-exec-native31b',['BERBERIS_CODE_CACHE=1','BERBERIS_CODE_CACHE_DIR='+g+'cross-exec-native31b','BERBERIS_CODE_CACHE_EXEC_TEST='+g+'cross-exec-native31b','BERBERIS_MODE=lite-translate-or-interpret','BERBERIS_INTEGER_IR=1','BERBERIS_UNIFIED_NATIVE=1'],'PersistentCodeRuntime.ReusesOptimizedCodeAcrossExec'),
('large-aot-native31b',['BERBERIS_AOT_STRESS=1'],'MappedAotTest.MoreThan64MiBOfCodeLoadsTheLastWindowOnDemand')]:
 r=subprocess.run(a+env+[g+'native31b/tests','--gtest_filter='+pattern],capture_output=True,text=True,timeout=180)
 (b/(name+'.log')).write_text(r.stdout+r.stderr);(b/(name+'.exit')).write_text(str(r.returncode));assert r.returncode==0,(name,r.stdout,r.stderr)
 print(name,'passed',flush=True)
