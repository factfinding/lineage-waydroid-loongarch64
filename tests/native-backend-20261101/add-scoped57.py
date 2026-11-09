from remote import *
import json,hashlib,shlex
files=json.loads((BASE/'files.json').read_text())
state=json.loads((BASE/'synced.json').read_text())
for name in ['interpreter/arm64/interpreter.h','runtime/arm64/runtime_library_loongarch64_test.cc']:
 if name in files:continue
 data=subprocess.check_output(SSH+['cat '+shlex.quote(ROOT+'/frameworks/libs/binary_translation/'+name)])
 for root in ['source','baseline-source']:
  p=BASE/root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 files.append(name);state[name]=hashlib.sha256(data).hexdigest()
(BASE/'files.json').write_text(json.dumps(files,indent=2)+'\n')
(BASE/'synced.json').write_text(json.dumps(state,indent=2)+'\n')
print('Scoped',len(files),'files')
