from pathlib import Path
import subprocess,os,resource,json,statistics
b=Path('/home/noctis/.local/share/waydroid/data/local/tmp/code-density-20261030');g='/data/local/tmp/code-density-20261030/'
a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--'];os.sched_setaffinity(0,{2})
rows=[]
for trial in range(5):
 for tag in (['baseline','candidate3'] if trial%2==0 else ['candidate3','baseline']):
  before=resource.getrusage(resource.RUSAGE_CHILDREN)
  r=subprocess.run(a+[g+tag+'/tests','--gtest_filter=FpDensityTest.IndexedLanesAliasesAndSpecialValuesMatchNativeArm','--gtest_repeat=20'],capture_output=True,text=True,timeout=120)
  after=resource.getrusage(resource.RUSAGE_CHILDREN)
  (b/f'fp-corpus-{trial}-{tag}.log').write_text(r.stdout+r.stderr);assert r.returncode==0
  rows.append({'trial':trial,'tag':tag,'cpu_seconds':after.ru_utime+after.ru_stime-before.ru_utime-before.ru_stime})
summary={t:statistics.median(r['cpu_seconds'] for r in rows if r['tag']==t) for t in ['baseline','candidate3']};summary['percent']=(summary['candidate3']/summary['baseline']-1)*100
(b/'fp-corpus.json').write_text(json.dumps({'note':'Includes translation, corpus execution and assertions, 20 repeats per trial; not per-FP instruction timing','rows':rows,'summary':summary},indent=2));print(summary,flush=True)
