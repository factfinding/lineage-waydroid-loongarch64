from remote import *
tag=sys.argv[1];assert tag.isalnum()
code='''from pathlib import Path
import subprocess,time
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101');tag=TAG
for i in range(600):
 p=b/('native-hotbench-'+tag+'.exit')
 if p.exists():break
 time.sleep(1)
assert p.exists() and p.read_text().strip()=='0'
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--','env','BERBERIS_NATIVE_DUMP=1','/data/local/tmp/native-backend-20261101/'+tag+'/tests','--gtest_filter=UnifiedNativeTest.EmissionInspection']
with (b/('emission-'+tag+'.log')).open('wb') as f:r=subprocess.run(a,stdout=f,stderr=subprocess.STDOUT,timeout=60)
(b/('emission-'+tag+'.exit')).write_text(str(r.returncode))
'''.replace('TAG',repr(tag))
run('''from pathlib import Path
import subprocess
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
p=b/('queue-emission-'+TAG+'.py');p.write_text(CODE)
with (b/('emission-'+TAG+'-launcher.log')).open('wb') as f:
 child=subprocess.Popen(['python3',str(p)],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print(child.pid)
'''.replace('TAG',repr(tag)).replace('CODE',repr(code)),True)
