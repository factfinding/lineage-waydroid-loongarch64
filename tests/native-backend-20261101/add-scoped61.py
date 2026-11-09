from remote import *
import json,hashlib,shlex
files=json.loads((BASE/'files.json').read_text());state=json.loads((BASE/'synced.json').read_text())
for name in ['guest_os_primitives/arm64/guest_context_arch.h','guest_os_primitives/arm64/ucontext_layout_test.cc']:
 if name in files:continue
 data=subprocess.check_output(SSH+['cat '+shlex.quote(ROOT+'/frameworks/libs/binary_translation/'+name)])
 for root in ['source','baseline-source']:
  p=BASE/root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 files.append(name);state[name]=hashlib.sha256(data).hexdigest()
name='runtime/arm64/unified_lifecycle_test.cc'
if name not in files:
 result=subprocess.run(SSH+['test ! -e '+shlex.quote(ROOT+'/frameworks/libs/binary_translation/'+name)],check=True)
 files.append(name);state[name]=None
(BASE/'files.json').write_text(json.dumps(files,indent=2)+'\n');(BASE/'synced.json').write_text(json.dumps(state,indent=2)+'\n')
print('Scoped',len(files),'files')
