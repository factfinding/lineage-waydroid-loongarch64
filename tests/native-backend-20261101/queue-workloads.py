from remote import *
tag=sys.argv[1];assert tag.isalnum()
code=(BASE/'workloads-native60.py').read_text().replace('native60',tag)
(BASE/('workloads-'+tag+'.py')).write_text(code)
queued='''from pathlib import Path
import time
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
full=b/(TAG+'-full.exit')
for i in range(360):
 if full.exists():break
 time.sleep(2)
assert full.exists() and full.read_text().strip()=='0', 'Full regression did not pass; no performance run'
exec(CODE)
'''.replace('TAG',repr(tag)).replace('CODE',repr(code))
run('''from pathlib import Path
import subprocess
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
p=b/('queue-workloads-'+TAG+'.py');p.write_text(CODE)
with (b/('workloads-'+TAG+'.log')).open('wb') as f:
 child=subprocess.Popen(['python3',str(p)],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print(child.pid)
'''.replace('TAG',repr(tag)).replace('CODE',repr(queued)),True)
