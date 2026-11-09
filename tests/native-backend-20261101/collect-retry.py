from remote import *
import base64,json
names=sys.argv[1:]
script='''from pathlib import Path
import base64,json
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
print(json.dumps({n:base64.b64encode((b/n).read_bytes()).decode() for n in NAMES}))
'''.replace('NAMES',repr(names))
data=json.loads(subprocess.check_output(SSH+['ssh la64-root python3 -'],input=script.encode()))
for n,v in data.items():
 assert Path(n).name==n
 (BASE/'evidence'/n).write_bytes(base64.b64decode(v))
print('Collected',len(data),'device artifacts')
