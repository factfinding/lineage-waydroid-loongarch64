from remote import *
import json,base64
v=int(sys.argv[1]);names=['vector_decode.inc',f'unified_vector{v}.inc','operations.json']
s='import pathlib,json,base64;p=pathlib.Path('+repr(LOG+f'/vector{v}/output')+');print(json.dumps({n:base64.b64encode((p/n).read_bytes()).decode() for n in '+repr(names)+'}))'
r=subprocess.run(SSH+['python3 -'],input=s.encode(),capture_output=True,check=True);d=json.loads(r.stdout)
for n,t in [(names[0],'source/optimizing_translator/'+names[0]),(names[1],'source/runtime/arm64/'+names[1]),(names[2],f'vector{v}-operations.json')]: (BASE/t).write_bytes(base64.b64decode(d[n]))
f=json.loads((BASE/'files.json').read_text());name='runtime/arm64/'+names[1]
if name not in f:f.append(name)
(BASE/'files.json').write_text(json.dumps(f,indent=2)+'\n')
