from remote import *
import json
expected=json.loads((BASE/'evidence/native9-hashes.json').read_text())
run('''from pathlib import Path
import subprocess,hashlib,json
b=Path(LOG)
for n,h in EXPECTED.items():assert hashlib.sha256((b/'native9'/n).read_bytes()).hexdigest()==h,n
subprocess.run(['scp','-q',str(b/'native9.tar.gz'),'la64-root:/home/noctis/native-backend-20261101-native9.tar.gz'],check=True)
print('Transferred frozen native9')
'''.replace('LOG',repr(LOG)).replace('EXPECTED',repr(expected)))
run('''from pathlib import Path
import subprocess,tarfile,hashlib,json
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101');p=b/'native9';p.mkdir(parents=True,exist_ok=True)
with tarfile.open('/home/noctis/native-backend-20261101-native9.tar.gz') as t:
 assert set(t.getnames())==set(EXPECTED)
 t.extractall(p,filter='data')
for n,h in EXPECTED.items():
 assert hashlib.sha256((p/n).read_bytes()).hexdigest()==h,n
 (p/n).chmod(0o755)
print('Verified private candidate files')
state=subprocess.check_output(['lxc-info','-P','/var/lib/waydroid/lxc','-n','waydroid','-sH'],text=True).strip()
if state=='STOPPED':
 with Path('/home/noctis/waydroid-native-backend-retry-20261101.log').open('ab') as f:
  child=subprocess.Popen(['runuser','-u','noctis','--','env','XDG_RUNTIME_DIR=/run/user/1000','WAYLAND_DISPLAY=wayland-0','DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus','waydroid','session','start'],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
 print('Started original-runtime Waydroid session',child.pid)
else: print('Container state',state)
'''.replace('EXPECTED',repr(expected)),True)
