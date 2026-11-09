from remote import *
import base64
name=sys.argv[1];assert name.isalnum()
script='''from pathlib import Path
import subprocess,base64
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
subprocess.run(a+['screencap','-p','/data/local/tmp/native-backend-20261101/'+NAME+'.png'],check=True,timeout=20)
print(base64.b64encode((b/(NAME+'.png')).read_bytes()).decode())
'''.replace('NAME',repr(name))
r=subprocess.check_output(SSH+['ssh la64-root python3 -'],input=script.encode());p=BASE/'evidence'/(name+'.png');p.write_bytes(base64.b64decode(r));print(p)
