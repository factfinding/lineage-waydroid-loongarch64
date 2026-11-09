from remote import *
import json,base64
tags=['native38','native39','native39b','native40','native40b','native41','native42','native43','native43b','native44','native45','native46','native47','native48','native49','native50','native51','native51b','native52','native53','native53b','native53c','native54','native54b','native54c']
names=[]
for tag in tags:names += ['build-'+tag+'.log','build-'+tag+'.exit',tag+'-hashes.json']
for stem in ['vector'+str(i) for i in range(38,47)]+['immediate47','indexed48','satmul49','table50','dot51','poly52','aes53','sha54']:
 names += [stem+'/work/report.json',stem+'/generate.log',stem+'-oracle/work/report.json',stem+'-oracle/generate.log']
script='from pathlib import Path;import json,base64;b=Path('+repr(LOG)+');print(json.dumps({n:base64.b64encode((b/n).read_bytes()).decode() for n in '+repr(names)+' if (b/n).is_file()}))'
d=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
for n,v in d.items():(BASE/'evidence'/n.replace('/','-')).write_bytes(base64.b64decode(v))
print('Collected',len(d),'build/oracle artifacts; missing inapplicable combinations omitted')
