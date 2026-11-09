from remote import *
import base64,json,tempfile,hashlib,shutil
script="""from pathlib import Path
import base64,json
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
print(json.dumps({n:base64.b64encode((b/n).read_bytes()).decode() for n in ['workloads.json','workloads.exit','installed-state.json']}))
"""
data=json.loads(subprocess.check_output(SSH+['ssh la64-root python3 -'],input=script.encode()))
for n,v in data.items():(BASE/'evidence'/n).write_bytes(base64.b64decode(v))
manifest=json.loads((BASE/'manifest.json').read_text())
with tempfile.TemporaryDirectory(prefix='native-patch-') as d:
 root=Path(d)
 for n in manifest:
  old=BASE/'baseline-source'/n
  if old.exists():
   dst=root/n;dst.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(old,dst)
 r=subprocess.run(['patch','-p1','-i',str(BASE/'implementation.patch')],cwd=d,capture_output=True,text=True,check=True)
 for n,m in manifest.items():assert hashlib.sha256((root/n).read_bytes()).hexdigest()==m['after'],n
 (BASE/'evidence/patch-replay.json').write_text(json.dumps({'files_matched':len(manifest),'output':r.stdout},indent=2))
p=BASE/'ACTIVATION_GATES.json';g=json.loads(p.read_text())
g['gates']['native_integer_cfg_memory_spills']='initial subset passed private differential and native tests; full integer coverage pending'
g['gates']['native_fault_and_async_signal_recovery']='real fault, activation spills, pending exit and mapped-AOT tests pass; guest delivery, sigreturn, nesting and reentry pending'
g['gates']['cross_application_correctness_and_performance']='pending; eight synthetic ARM workloads correct, but RLE elapsed-time regression +22.66% in three-round median needs investigation'
g['private_candidate_sha256']=json.loads((BASE/'evidence/native4-hashes.json').read_text())['libberberis_arm64.so']
g['regression_tests']={'passed':4104,'skipped':12,'new_native_tests':8,'full_new_backend_coverage':False}
p.write_text(json.dumps(g,indent=2,ensure_ascii=False)+'\n')
print('Collected installed identity and workloads; patch replay verified for',len(manifest),'files')
