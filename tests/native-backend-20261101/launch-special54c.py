from remote import *
code=(BASE/'special-native54c.py').read_text()
run('''from pathlib import Path
import subprocess
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
assert (b/'native54c-full.exit').read_text().strip()=='0'
p=b/'special-native54c.py';p.write_text(CODE)
with (b/'special-native54c-launcher.log').open('wb') as f:
 child=subprocess.Popen(['python3',str(p)],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print(child.pid)
'''.replace('CODE',repr(code)),True)
