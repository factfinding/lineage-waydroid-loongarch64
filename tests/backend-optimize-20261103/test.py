from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'native-backend-20261101'))
from remote import run
b=Path(__file__).resolve().parent;tag,mode=sys.argv[1:3];assert tag.isalnum();prior=sys.argv[3] if len(sys.argv)>3 else ''
patterns={'focused':'UnifiedNativeTest.*:HostBridgeBoundaryTest.*:MappedAotTest.UnifiedNative*','growth':'UnifiedNativeTest.ExtendedRegionBoundaryCostComparison','leafbench':'HostBridgeBoundaryTest.MemoryLeafCostComparison','cache':'PersistentCodeCacheTest.*:AsyncPreinstallTest.*:PersistentCodeRuntime.*','full':'*','indexbench':'PersistentCodeCacheTest.ReadIndexDemandBenchmark','hotbench':'UnifiedNativeTest.HotpathCostComparison'}
pattern=patterns[mode]
code=r'''from pathlib import Path
import subprocess,os,json,time
b=Path('/home/noctis/backend-optimize-20261103');a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--']
if PRIOR:
 previous=b/((PRIOR if PRIOR.startswith('native') else TAG+'-'+PRIOR)+'.exit')
 for attempt in range(1200):
  if previous.exists():break
  time.sleep(1)
 assert previous.exists() and previous.read_text().strip()=='0',str(previous)
assert subprocess.run(a+['pidof','com.miHoYo.ys.bilibili'],capture_output=True).returncode!=0
os.sched_setaffinity(0,{2})
args=a+['env']
if MODE=='indexbench':args+=['BERBERIS_CACHE_INDEX_BENCH=1']
if MODE in ('hotbench','growth'):args+=['BERBERIS_NATIVE_HOTPATH_BENCH=1']
if MODE=='leafbench':args+=['BERBERIS_BRIDGE_BENCH=1']
args+=['/data/local/tmp/native-backend-20261101/'+TAG+'/tests','--gtest_filter='+PATTERN,'--gtest_output=xml:/data/local/tmp/native-backend-20261101/'+TAG+'-'+MODE+'.xml']
with (b/(TAG+'-'+MODE+'.log')).open('wb') as f:r=subprocess.run(args,stdout=f,stderr=subprocess.STDOUT,timeout=900)
(b/(TAG+'-'+MODE+'.exit')).write_text(str(r.returncode))
'''.replace('TAG',repr(tag)).replace('MODE',repr(mode)).replace('PATTERN',repr(pattern)).replace('PRIOR',repr(prior))
run('''from pathlib import Path
import subprocess
b=Path('/home/noctis/backend-optimize-20261103');b.mkdir(exist_ok=True);p=b/NAME;p.write_text(CODE)
with p.with_suffix('.launcher.log').open('wb') as f:c=subprocess.Popen(['python3',str(p)],stdin=subprocess.DEVNULL,stdout=f,stderr=subprocess.STDOUT,start_new_session=True)
print(c.pid)
'''.replace('NAME',repr(tag+'-'+mode+'.py')).replace('CODE',repr(code)),True)
