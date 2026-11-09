from remote import *
tag=sys.argv[1];assert tag.isalnum()
code=(BASE/'special-native54c.py').read_text().replace('native54c',tag)
prefix='''from pathlib import Path
import time
q=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101/native-hotbench-TAG.exit')
for i in range(900):
 if q.exists(): break
 time.sleep(1)
assert q.exists() and q.read_text().strip()=='0'
'''.replace('TAG',tag)
code=prefix+code+"\n(b/('special-"+tag+".exit')).write_text('0')\n"
run('''from pathlib import Path
import subprocess
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
p=b/('special-'+TAG+'.py');p.write_text(CODE)
with (b/('special-'+TAG+'-launcher.log')).open('wb') as f:
 child=subprocess.Popen(['python3',str(p)],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print(child.pid)
'''.replace('TAG',repr(tag)).replace('CODE',repr(code)),True)
