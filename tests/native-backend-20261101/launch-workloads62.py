from remote import *
import shlex
source=(BASE/'workloads-native62.py').read_text()
run('''from pathlib import Path
import subprocess
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
p=b/'workloads-native62.py';p.write_text(SOURCE)
with (b/'workloads-native62.log').open('wb') as f:
 child=subprocess.Popen(['python3',str(p)],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print(child.pid)
'''.replace('SOURCE',repr(source)),True)
