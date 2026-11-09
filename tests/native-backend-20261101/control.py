from remote import *
import tarfile,hashlib,json,base64,shlex
cmd=sys.argv[1]
files=json.loads((BASE/"files.json").read_text())
if cmd=='sync':
 state=BASE/'synced.json'
 if state.exists(): old=json.loads(state.read_text())
 else:
  old={n:hashlib.sha256((BASE/'baseline-source'/n).read_bytes()).hexdigest() if (BASE/'baseline-source'/n).exists() else None for n in files}
 for n in files:
  if n not in old:
   p=BASE/'baseline-source'/n
   old[n]=hashlib.sha256(p.read_bytes()).hexdigest() if p.exists() else None
 payload={n:base64.b64encode((BASE/'source'/n).read_bytes()).decode() for n in files}
 run('''import pathlib,hashlib,base64
root=pathlib.Path(ROOT)/'frameworks/libs/binary_translation'
old=OLD
payload=PAYLOAD
for n,h in old.items():assert (hashlib.sha256((root/n).read_bytes()).hexdigest() if (root/n).exists() else None)==h,n
for n,b in payload.items():
 data=base64.b64decode(b)
 (root/n).parent.mkdir(parents=True,exist_ok=True)
 if not (root/n).exists() or (root/n).read_bytes()!=data:(root/n).write_bytes(data)
print('Scoped files synchronized; prior hashes verified')
'''.replace('ROOT',repr(ROOT)).replace('OLD',repr(old)).replace('PAYLOAD',repr(payload)))
 state.write_text(json.dumps({n:hashlib.sha256((BASE/'source'/n).read_bytes()).hexdigest() for n in files},indent=2))
elif cmd=='build':
 tag=sys.argv[2]; assert tag.isalnum()
 targets=sys.argv[3:] or ['libberberis_arm64','berberis_runtime_arm64_loongarch64_tests','berberis_program_runner_arm64','berberis_aot','berberis_aot_worker']
 script='cd '+shlex.quote(ROOT)+'\nsource build/envsetup.sh\nlunch lineage_waydroid_loongarch64-bp4a-userdebug\nm -j8 '+shlex.join(targets)+'\nresult=$?\necho $result > '+shlex.quote(LOG+'/build-'+tag+'.exit')+'\nexit $result\n'
 run('''import pathlib,subprocess
b=pathlib.Path(LOG);b.mkdir(parents=True,exist_ok=True)
s=b/('build-'+TAG+'.sh');s.write_text(SCRIPT)
with (b/('build-'+TAG+'.log')).open('wb') as f:
 p=subprocess.Popen(['bash',str(s)],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print(p.pid)
'''.replace('LOG',repr(LOG)).replace('TAG',repr(tag)).replace('SCRIPT',repr(script)))
elif cmd=='status':
 tag=sys.argv[2]
 run('''from pathlib import Path
b=Path(LOG)
e=b/('build-'+TAG+'.exit');print('exit=',e.read_text() if e.exists() else 'running')
f=b/('build-'+TAG+'.log');print(f.read_text(errors='replace')[-3500:])
'''.replace('LOG',repr(LOG)).replace('TAG',repr(tag)))
elif cmd=='stage':
 tag=sys.argv[2];assert tag.isalnum()
 run('''import pathlib,tarfile,hashlib,json,subprocess,shutil
b=pathlib.Path(LOG);out=pathlib.Path(ROOT)/'out/target/product/waydroid_loongarch64';tag=TAG
assert (b/('build-'+tag+'.exit')).read_text().strip()=='0'
files={'tests':'data/nativetest64/berberis_runtime_arm64_loongarch64_tests/berberis_runtime_arm64_loongarch64_tests','libberberis_arm64.so':'system/lib64/libberberis_arm64.so','runner':'system/bin/berberis_program_runner_arm64','berberis_aot':'system/bin/berberis_aot','berberis_aot_worker':'system/bin/berberis_aot_worker'}
p=b/tag;p.mkdir(exist_ok=True)
for n,f in files.items():shutil.copy2(out/f,p/n)
hashes={n:hashlib.sha256((p/n).read_bytes()).hexdigest() for n in files}
(b/(tag+'-hashes.json')).write_text(json.dumps(hashes,indent=2));print(hashes)
with tarfile.open(b/(tag+'.tar.gz'),'w:gz') as t:
 for n in files:t.add(p/n,arcname=n)
subprocess.run(['scp','-q',str(b/(tag+'.tar.gz')),'la64-root:/home/noctis/native-backend-20261101-'+tag+'.tar.gz'],check=True)
'''.replace('ROOT',repr(ROOT)).replace('LOG',repr(LOG)).replace('TAG',repr(tag)))
 run('''import pathlib,tarfile
p=pathlib.Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')/TAG;p.mkdir(parents=True,exist_ok=True)
with tarfile.open('/home/noctis/native-backend-20261101-'+TAG+'.tar.gz') as t:t.extractall(p,filter='data')
for f in p.iterdir():f.chmod(0o755)
print('Private test stage',p)
'''.replace('TAG',repr(tag)),True)
elif cmd=='test':
 tag,mode=sys.argv[2:4];assert tag.isalnum() and mode.isalnum()
 pattern={'lifecycle':'UnifiedLifecycleTest.*:UContextLayout.*','exclusive':'UnifiedNativeTest.Exclusive*:UnifiedIRTest.Exclusive*:MappedAotTest.UnifiedNativeExclusive*','memoryatomic':'UnifiedNativeTest.MemoryTag*:UnifiedNativeTest.OrderedMemory*:UnifiedNativeTest.Atomic*:UnifiedIRTest.Atomic*:UnifiedIRTest.MemoryTag*:UnifiedIRTest.OrderedMemory*:MappedAotTest.UnifiedNativeAtomic*:LoongArch64RuntimeLibraryTest.LiteMte*:LoongArch64RuntimeLibraryTest.LiteTranslatesMte*','newvector':'UnifiedNativeTest.IntegerVector*:UnifiedIRTest.IntegerVector*:MappedAotTest.UnifiedNativeVectorOperations*','pure':'UnifiedNativeTest.*:UnifiedIRTest.*-UnifiedNativeTest.IndexedSignedFaultRestoresDirtyPureResultsAndAliasedDestination','diagnostics':'BackendDiagnosticsTest.*','foundation':'UnifiedNativeTest.*:UnifiedIRTest.*:RecoveryMapTest.*:MappedAotTest.UnifiedNative*','targeted':'FpSpanTest.*:ExtendedValueIRTest.*:*ScalarFcvtOracleTest*:*Hotpath*:GeneralSimdTest.NewMemoryLoadsRecoverBeforeDestinationOrWritebackCommit:Geekbench2Test.NonTemporalPairsRecoverEveryMemoryAccess:LoongArch64RuntimeLibraryTest.LiteScaledAddressesPreserveTagsExtensionsAndAliases','bench':'HostBridgeBoundaryTest.IndependentCostBenchmark:FpZeroFastPathTest.IndependentCostBenchmark','hotbench':'HotpathCostTest.*','full':'*'}[mode]
 run('''import pathlib,subprocess
b=pathlib.Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101');tag=TAG;mode=MODE
s=b/(tag+'-'+mode+'.py')
s.write_text(CODE)
with (b/(tag+'-'+mode+'-launcher.log')).open('wb') as f:
 p=subprocess.Popen(['python3',str(s)],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print('Started',p.pid)
'''.replace('TAG',repr(tag)).replace('MODE',repr(mode)).replace('CODE',repr('''import os,pathlib,subprocess
b=pathlib.Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101')
os.sched_setaffinity(0,{2})
args=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--','env']
if MODE=='diagnostics':args+=['BERBERIS_BACKEND_DIAGNOSTICS=1']
if MODE=='hotbench':args+=['BERBERIS_HOTPATH_BENCH=1']
if MODE=='bench':args+=['BERBERIS_BRIDGE_BENCH=1','BERBERIS_FP_ZERO_BENCH=1']
args+=['/data/local/tmp/native-backend-20261101/'+TAG+'/tests','--gtest_filter='+PATTERN,'--gtest_output=xml:/data/local/tmp/native-backend-20261101/'+TAG+'-'+MODE+'.xml']
with (b/(TAG+'-'+MODE+'.log')).open('wb') as f:r=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT,timeout=600)
(b/(TAG+'-'+MODE+'.exit')).write_text(str(r.returncode))
'''.replace('MODE',repr(mode)).replace('TAG',repr(tag)).replace('PATTERN',repr(pattern)))),True)
elif cmd=='teststatus':
 tag,mode=sys.argv[2:4]
 run('''from pathlib import Path
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/native-backend-20261101');n=NAME
for ext in ['.exit','.log','-launcher.log']:
 p=b/(n+ext);print(ext,p.read_text(errors='replace')[-3500:] if p.exists() else 'pending')
'''.replace('NAME',repr(tag+'-'+mode)),True)
