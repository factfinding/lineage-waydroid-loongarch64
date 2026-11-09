from remote import *
import json,base64
names=['vector38/work/report.json','vector39/work/report.json','vector40/work/report.json','vector39-oracle/work/report.json','vector39-oracle/generate.log','build-native38.log','build-native38.exit','build-native39.log','build-native39.exit','build-native39b.log','build-native39b.exit','native38-hashes.json','native39-hashes.json','native39b-hashes.json']
script='from pathlib import Path;import json,base64;p=Path('+repr(LOG)+');print(json.dumps({n:base64.b64encode((p/n).read_bytes()).decode() for n in '+repr(names)+'}))'
d=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
for n,v in d.items():(BASE/'evidence'/n.replace('/','-')).write_bytes(base64.b64decode(v))
print('Collected',len(d),'build and oracle artifacts')
