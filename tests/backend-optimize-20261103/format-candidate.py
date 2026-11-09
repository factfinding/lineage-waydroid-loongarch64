from pathlib import Path
import json,base64,subprocess,sys,difflib,shutil
b=Path(__file__).resolve().parent
sys.path.insert(0,str(b.parent/'native-backend-20261101'))
from remote import SSH,ROOT,LOG
payload={}
for n in json.loads((b/'candidate-native84b.json').read_text()):
 before=(b/'baseline-source'/n).read_text();after=(b/'candidate-native84b'/n).read_text()
 ranges=[]
 for op,a,z,c,d in difflib.SequenceMatcher(None,before.splitlines(),after.splitlines()).get_opcodes():
  if op!='equal':ranges.append([c+1,max(c+1,d)])
 payload[n]={'text':after,'ranges':ranges}
script='''from pathlib import Path
import json,subprocess
b=Path(LOG)/'format-native84';b.mkdir(exist_ok=True);(b/'.clang-format').write_text(STYLE)
result={}
for n,v in PAYLOAD.items():
 p=b/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(v['text'])
 if v['ranges']:subprocess.run([ROOT+'/prebuilts/clang/host/linux-x86/clang-stable/bin/clang-format','-i']+['--lines=%s:%s'%tuple(r) for r in v['ranges']]+[str(p)],check=True)
 result[n]=p.read_text()
print(json.dumps(result))
'''.replace('LOG',repr(LOG)).replace('ROOT',repr(ROOT)).replace('STYLE',repr((b.parent/'native-backend-20261101/source/.clang-format').read_text())).replace('PAYLOAD',repr(payload))
r=json.loads(subprocess.check_output(SSH+['python3 -'],input=script.encode()))
for n,s in r.items():
 p=b/'candidate-formatted'/n;p.parent.mkdir(parents=True,exist_ok=True);p.write_text(s)
print('Formatted changed lines in',len(r),'isolated candidate files')
