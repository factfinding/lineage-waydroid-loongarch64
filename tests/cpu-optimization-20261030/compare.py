import pathlib,subprocess,os,json,re,statistics
b=pathlib.Path('/home/noctis/.local/share/waydroid/data/local/tmp/cpu-optimization-20261030');a=['lxc-attach','-P','/var/lib/waydroid/lxc','-n','waydroid','--','env']
os.sched_setaffinity(0,{2})
rows=[]
for trial in range(3):
 for tag in (['baseline3','candidate3'] if trial%2==0 else ['candidate3','baseline3']):
  args=a+['BERBERIS_BRIDGE_BENCH=1','BERBERIS_FP_ZERO_BENCH=1','/data/local/tmp/cpu-optimization-20261030/'+tag+'/tests','--gtest_filter=HostBridgeBoundaryTest.IndependentCostBenchmark:FpZeroFastPathTest.IndependentCostBenchmark']
  r=subprocess.run(args,capture_output=True,text=True,timeout=90)
  (b/('comparison-'+str(trial)+'-'+tag+'.log')).write_text(r.stdout+r.stderr)
  assert r.returncode==0,(tag,r.stdout[-2000:])
  for line in r.stdout.splitlines():
   if line.startswith(('BRIDGE_COST ','FP_ZERO_COST ')):
    kind,data=line.split(' ',1);d=json.loads(data);d.update(kind=kind,tag=tag,trial=trial);rows.append(d)
result={}
for mode in ['wrapped-one','wrapped-sixteen']:
 d={tag:statistics.median(r['cpu_ns']/r['calls'] for r in rows if r['tag']==tag and r.get('mode')==mode) for tag in ['baseline3','candidate3']}
 d['percent']=(d['candidate3']/d['baseline3']-1)*100;result[mode]=d
for zero in range(2):
 for fz in range(2):
  d={tag:statistics.median(r['cpu_ns']/30000 for r in rows if r['tag']==tag and r['kind']=='FP_ZERO_COST' and r['zero']==zero and r['fz']==fz) for tag in ['baseline3','candidate3']}
  d['percent']=(d['candidate3']/d['baseline3']-1)*100;result[f'fp-zero{zero}-fz{fz}-ns_per_region']=d
(b/'comparison.json').write_text(json.dumps({'rows':rows,'summary':result},indent=2));print(json.dumps(result,indent=2),flush=True)
