from remote import *
import json,difflib,shlex
for name in json.loads((BASE/'files.json').read_text()):
 if not name.endswith(('.h','.cc')):continue
 p=BASE/'source'/name;orig=BASE/'baseline-source'/name
 s=p.read_text()
 ranges=[]
 if orig.exists():
  ranges=[(c+1,max(c+1,d)) for op,x,y,c,d in difflib.SequenceMatcher(None,orig.read_text().splitlines(),s.splitlines(),autojunk=False).get_opcodes() if op!='equal']
 args=[ROOT+'/prebuilts/clang/host/linux-x86/clang-r563880c/bin/clang-format','--assume-filename='+ROOT+'/frameworks/libs/binary_translation/'+name]+['--lines='+str(x)+':'+str(y) for x,y in ranges]
 r=subprocess.run(SSH+[shlex.join(args)],input=s.encode(),capture_output=True,check=True);p.write_bytes(r.stdout)
 print(name)
