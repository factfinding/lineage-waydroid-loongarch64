from remote import *
tag,dependency=sys.argv[1:3];assert tag.isalnum() and dependency.isalnum()
code='''from pathlib import Path
import subprocess,os,time
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
p=b/('special-'+DEPENDENCY+'.exit')
for i in range(900):
 if p.exists():break
 time.sleep(1)
assert p.exists() and p.read_text().strip()=='0'
os.sched_setaffinity(0,{2})
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--','env','BERBERIS_NATIVE_GUARD_BENCH=1','/data/local/tmp/native-backend-20261101/'+TAG+'/tests','--gtest_filter=UnifiedNativeTest.FloatingGuardPipelineCost']
with (b/('guard-bench-'+TAG+'.log')).open('wb') as f:r=subprocess.run(a,stdout=f,stderr=subprocess.STDOUT,timeout=60)
(b/('guard-bench-'+TAG+'.exit')).write_text(str(r.returncode))
'''.replace('TAG',repr(tag)).replace('DEPENDENCY',repr(dependency))
run('''from pathlib import Path
import subprocess
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101');p=b/('queue-guard-'+TAG+'.py');p.write_text(CODE)
with (b/('guard-bench-'+TAG+'-launcher.log')).open('wb') as f:
 p=subprocess.Popen(['python3',str(p)],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print(p.pid)
'''.replace('TAG',repr(tag)).replace('CODE',repr(code)),True)
