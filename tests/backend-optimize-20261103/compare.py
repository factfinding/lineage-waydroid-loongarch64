from pathlib import Path
import json,statistics
b=Path(__file__).resolve().parent;v=b/'evidence/validation'
def rows(tag,mode,prefix):return [json.loads(s[len(prefix):]) for s in (v/(tag+'-'+mode+'.log')).read_text().splitlines() if s.startswith(prefix)]
old=rows('native84base','hotbench','NATIVE_HOTPATH_COST ');new=rows('native84d','hotbench','NATIVE_HOTPATH_COST ')
out={'baseline_runtime_sha256':'6091811c63780f8d21c666826a4803b7b9b9032aa77562cbe88e2a36ce72afdb','candidate_runtime_sha256':'22d1e58186fd49d6629091fb0e31060190b184a9f5fbc141af42d69c5c59d54c','hotpaths':[]}
for i in range(7):
 groups=[[x for x in r if x['native']==1 and x['fixture']==i] for r in [old,new]]
 assert all(len(g)==7 for g in groups)
 a,z=[{k:statistics.median(x[k] for x in g) for k in ['instructions','cpu_ns','bytes','calls']} for g in groups]
 row={'fixture':i,'before':a,'after':z,'reduction_percent':{k:100*(1-z[k]/a[k]) for k in ['instructions','cpu_ns','bytes']}};out['hotpaths'].append(row)
 if i<5:assert z['instructions']==a['instructions'] and z['cpu_ns']<a['cpu_ns']*1.03,row
 else:assert z['instructions']<a['instructions'] and z['cpu_ns']<a['cpu_ns'],row
for mode,prefix,key in [('growth','REGION_BOUNDARY_COST ','merged'),('leafbench','MEMORY_LEAF_COST ','leaf')]:
 r=rows('native84d',mode,prefix);a,z=[statistics.median(x['cpu_ns']/x['calls'] for x in r if x[key]==i) for i in [0,1]]
 assert z<a
 out[mode]={'before_cpu_ns_per_call':a,'after_cpu_ns_per_call':z,'reduction_percent':100*(1-z/a)}
(b/'evidence/comparison.json').write_text(json.dumps(out,indent=2));print(json.dumps(out,indent=2))
