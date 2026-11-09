from remote import *
import json,hashlib,shlex
name='guest_os_primitives/Android.bp'
files=json.loads((BASE/'files.json').read_text());state=json.loads((BASE/'synced.json').read_text())
if name not in files:
 data=subprocess.check_output(SSH+['cat '+shlex.quote(ROOT+'/frameworks/libs/binary_translation/'+name)])
 for root in ['source','baseline-source']:
  p=BASE/root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 files.append(name);state[name]=hashlib.sha256(data).hexdigest()
 (BASE/'files.json').write_text(json.dumps(files,indent=2)+'\n');(BASE/'synced.json').write_text(json.dumps(state,indent=2)+'\n')
p=BASE/'source'/name;s=p.read_text();s+='\n// Shared ARM64 signal ABI checks also run in the native backend device suite.\nfilegroup {\n    name: "berberis_arm64_ucontext_layout_test_srcs",\n    srcs: ["arm64/ucontext_layout_test.cc"],\n}\n';p.write_text(s)
p=BASE/'source/runtime/arm64/Android.bp';s=p.read_text().replace('"../../guest_os_primitives/arm64/ucontext_layout_test.cc"','":berberis_arm64_ucontext_layout_test_srcs"');p.write_text(s)
p=BASE/'source/runtime/arm64/unified_lifecycle_test.cc';s=p.read_text().replace('NativeGuest inner({Add(0, 0, 5), Ret});','NativeGuest inner({0xd503201f, 0xd503201f, Add(0, 0, 5), Ret});').replace('NativeGuest body({Add(0, 0, 5), Ret});','NativeGuest body({0xd503201f, 0xd503201f, Add(0, 0, 5), Ret});').replace('NativeGuest outer({0xa9bf7bfe, 0xd63f0280, 0xa8c17bfe, Str(0, 19, 8), Ret});','NativeGuest outer({0xa9bf7bfe, 0xd503201f, 0xd503201f, 0xd63f0280,\n                       0xa8c17bfe, Str(0, 19, 8), 0xd503201f, Ret});').replace('NativeGuest body({Add(0, 0, 7), Ldr(1, 1, 0), Add(0, 0, 9), Ret});','NativeGuest body({Add(0, 0, 7), Ldr(1, 1, 0), Add(0, 0, 9), 0xd503201f, 0xd503201f, Ret});').replace('p.end_pc = body.pc + 16;', 'p.end_pc = body.pc + 24;');p.write_text(s)
