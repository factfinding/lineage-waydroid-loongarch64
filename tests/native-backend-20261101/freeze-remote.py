from remote import *
import json,base64,hashlib
name=sys.argv[1];assert name.isalnum()
expected=json.loads((BASE/'synced.json').read_text())
script='''import pathlib,json,base64,hashlib
root=pathlib.Path(ROOT)/'frameworks/libs/binary_translation';out={}
for n,h in EXPECTED.items():
 data=(root/n).read_bytes();assert hashlib.sha256(data).hexdigest()==h,n
 out[n]=base64.b64encode(data).decode()
print(json.dumps(out))
'''.replace('ROOT',repr(ROOT)).replace('EXPECTED',repr(expected))
data=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
for n,v in data.items():
 p=BASE/('checkpoint-'+name)/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(base64.b64decode(v))
print('Frozen',name,len(data),'verified source files')
