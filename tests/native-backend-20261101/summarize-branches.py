from pathlib import Path
import json,statistics
b=Path(__file__).parent/'evidence';summary={}
for phase in ['prelayout','native17']:
 rows=json.loads((b/f'perf-branches-{phase}.json').read_text());out={}
 for name in sorted({x['workload'] for x in rows}):
  sub=[x for x in rows if x['workload']==name];groups={}
  for tag,on in sorted({(x['candidate'],x['on']) for x in sub}):
   group=[x for x in sub if (x['candidate'],x['on'])==(tag,on)]
   assert len(group)==3 and all(v['running_percent']==100 for x in group for v in x['counters'].values())
   groups[tag+':'+on]={k:statistics.median(x['counters'][k]['value'] for x in group) for k in group[0]['counters']}
   groups[tag+':'+on]['elapsed_ns']=statistics.median(x['elapsed_ns'] for x in group)
  base=groups[next(k for k in groups if k.endswith(':0'))]
  for g in groups.values():g['percent_vs_off']={k:(g[k]/v-1)*100 for k,v in base.copy().items() if isinstance(v,(float,int))}
  out[name]=groups
 summary[phase]=out
(b/'branch-attribution-native17.json').write_text(json.dumps(summary,indent=2)+'\n')
for phase,out in summary.items():
 print(phase)
 for name,groups in out.items():
  for tag,g in groups.items():print(name,tag,{k:round(v,3) for k,v in g['percent_vs_off'].items()})
